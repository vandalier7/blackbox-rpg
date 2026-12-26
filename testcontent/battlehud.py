"""The battle's panels in the game's own window.

They are terminal panels: text in cells, line borders, flat colors. The window
adds pictures to them (portraits, icons, bars that move smoothly), and has
room to show more: enemies carry their own name, next move and HP, and the
enemy panel tells about the one being aimed at. Skills and Spells only show
costs and cooldowns; the picking is done in the menus.
Nothing here runs in a terminal; battleview.py draws those.
"""
import textwrap
import time

import tui
import active_skills
import battle_skills
import combat
import skill_panel
import status_icons
from testcontent import squads as SQ

HP, HP_EMPTY = "#6bda73", "#452f37"
POWER = {"SP": ("#eaba49", "#3d3524"), "MP": ("#55b5f6", "#27313c")}
FACE = 9                     # cells a portrait takes, with its gap
SPEED = {True: ("#49bd70", "#c8b840"),       # Clest's, and the spillover on it
         False: ("#cc4a60", "#d08e38")}      # the enemies'
SPEED_W = 30
BEHIND = 2.5                 # rows of ground behind the feet of whoever is farthest
TIPS = (                     # the Info box when nothing is being described
    ("The fight goes on", "Everyone acts in order of SPD, fastest first."),
    ("Speed", "The fastest side fills the speed bar. When it's full, they move again."),
    ("Watch them", "What an enemy will do next is shown over its head."),
    ("Statuses", "The number on a status is its stacks, or the turns it has left."),
)


SKY = 2                      # rows of the picture above the stage, with the speed bar


def on(view):
    """Is this battle shown in the window?"""
    return tui.core.backend is not None and view.full


def geom(fx, fy, fw, fh):
    """Where the panels go, inside the frame's border."""
    x, y, w = fx + 1, fy + 1, fw - 2
    top, hud = 6, 10
    info = min(42, w // 3)
    hud_y = fy + fh - 1 - hud
    party = min(44, w * 34 // 100)
    skills, spells = min(32, w * 25 // 100), min(25, w * 19 // 100)
    foes = x + party + skills + spells
    return {
        "frame": (fx, fy, fw, fh),
        "log": (x, y, w - info, top),
        "info": (x + w - info, y, info, top),
        "speed": (x + (w-SPEED_W)//2, y + top + 1, SPEED_W, 2),
        "stage": (x, y + top + SKY, w, hud_y - y - top - SKY),
        "party": (x, hud_y, party, hud),
        "skills": (x + party, hud_y, skills, hud),
        "spells": (x + party + skills, hud_y, spells, hud),
        "foes": (foes, hud_y, x + w - foes, hud),
    }


def last_speed(view, read):
    """What the speed bar shows: read()'s answer while the fight is on. Once it
    is decided there's nobody left to outrun, so the bar keeps its last answer."""
    b = view.b
    over = (b.result is not None or not b.clest.alive
            or not any(e.alive for e in SQ.victory_targets(b)))
    if view.speed_held is None or not over:
        view.speed_held = read()
    return view.speed_held


def speed_state(view):
    """(owner, value, needed) as the bar shows them. From the moment a round is
    confirmed the bar already has what the round will add, and a boost stays
    in it until its card has flown. Only the picture: the rules are combat's."""
    b = view.b
    who = b.extra
    if who is not None and not view.speed_spent:     # (combat took it off already)
        mine = who is b.clest
        need = who.speed_threshold or (
            combat.SEEKER_SPEED_THRESHOLD if mine else combat.ENEMY_SPEED_THRESHOLD)
        return who, (b.speed_counter if mine else b.enemy_speed_counter) + need, need
    owner, progress, need, gap = b.speed_progress()
    return owner, progress + (gap if view.speed_ahead else 0), need


def draw_speed(view):
    p, clest = view.speed_bar, view.b.clest
    p.clear_content()
    owner, value, need = last_speed(view, lambda: speed_state(view))
    tone, spill = SPEED[owner is clest] if owner else ("gray", "gray")
    p.write(1, owner.name if owner else "Speed tied", fg=tone, align="center",
            bold=value >= need)
    if not view.speed_carded:        # (the boost's card holds the bar meanwhile)
        p.art = [{"kind": "speed", "key": (view.speed_key, owner is clest if owner else None),
                  "x": 0, "y": 0, "w": p.iw, "value": value / max(1, need),
                  "fg": tone, "spill": spill}]


def look(view):
    """Which background: the time of day it was when the fight began.
    (window/art.py FIELDS has them all.)"""
    stage = getattr(view.b.game, "stage", None)
    return {"Night": "night", "Dawn": "dawn", "Dusk": "dusk"}.get(stage(), "day") if stage else "night"


def ground(view):
    """The kind of patch they fight on, if it has a battlefield."""
    return patch_ground(view.b.game)


def patch_ground(game):
    """The kind of patch the party is on, if it can be drawn (window/arena.py)."""
    from window import arena
    world = getattr(game, "world", None)
    if world is None or getattr(game, "city", None):
        return None
    kind = world.area.patch(world.x, world.y).kind
    return kind if kind in arena.ARENAS else None


def backdrop(view):
    """What lies behind the fight."""
    p, stage = view.frame, view.stage
    horizon, top = stage.y - p.y + stage.h*.36, view.speed_bar.y - p.y
    if not view.ground:
        return {"kind": "field", "look": view.look, "clear": top, "horizon": horizon}
    if view.ground_at[0] != (stage.w, stage.h):      # it stays when an enemy falls
        view.ground_at = (stage.w, stage.h), min(row + len(view._cells(who) or ())
                                                 for who in (*members(view), *view.b.enemies)
                                                 for row, _ in [view.spots()[id(who)]])
    behind = stage.y - p.y + view.ground_at[1] - BEHIND
    return {"kind": "arena", "patch": view.ground, "look": view.look, "top": top - 2,
            "rows": stage.y + stage.h + 1 - p.y - top + 2, "horizon": min(horizon, behind)}


def members(view):
    return (view.b.clest, view.b.pine)


def draw_party(view):
    """Each member: name, DEF and SPD, then HP and SP or MP."""
    p, b = view.party, view.b
    p.clear_content()
    turn = (getattr(view, "_selecting", None) or getattr(view, "_choosing", None) or b.acting)
    for i, who in enumerate(members(view)):
        top = i * 4
        own = "yellow" if who is b.clest else "cyan"
        p.write(top, ("> " if who is turn else "") + who.name, fg=own, bold=True, col=FACE)
        p.write(top, f"DEF {view.stat(who, 'defense'):g}  SPD {view.stat(who, 'spd'):g}", fg="gray", align="right")
        if "HP" in who.stats and not who.alive:
            left = max(1, SQ.PINE_GETS_UP - getattr(b, "pine_down", 0))
            p.write(top + 1, f"knocked out, up in {left}", fg="red", col=FACE)
            continue
        for row, stat in ((1, "HP"), (2, "MP" if who is b.pine else "SP")):
            if stat in who.stats:
                color = _color(view, who, stat)
                p.write(top + row, stat, fg=color, col=FACE, bold=True)
                p.write(top + row, f"{view.now(who, stat)}/{who.most(stat)}", fg=color,
                        bold=True, align="right")


def _color(view, who, stat):
    if stat != "HP":
        return POWER[stat][0]
    if view.now(who, "HP") <= who.most("HP") * .25:
        return tui.glow("#ff5c5c", dim=.6, period=1.2)
    return view.hp_color(who, HP)


def party_art(view):
    p, out = view.party, [{"kind": "paper"}]
    for i, who in enumerate(members(view)):
        cells = view._cells(who)
        y = 1 + i * 4
        if cells:
            out.append({"kind": "portrait", "cells": cells, "x": 1.5, "y": y})
        if "HP" in who.stats and not who.alive:
            continue
        for row, stat in ((1, "HP"), (2, "MP" if who is view.b.pine else "SP")):
            if stat in who.stats:
                out.append({"kind": "bar", "key": (id(who), stat, "panel"),
                            "x": 1 + FACE + 3, "y": y + row, "w": p.iw - FACE - 3 - 8,
                            "value": view.now(who, stat) / max(1, who.most(stat)),
                            "fg": _color(view, who, stat),
                            "empty": HP_EMPTY if stat == "HP" else POWER[stat][1]})
    return out


def _list(panel, name, rows, slots):
    """What is equipped, its cost and its cooldown, to look at: the picking
    is done in the menus. rows: (squares, name, cost, its color, state, cooldown)"""
    panel.clear_content()
    title = f"{name} {len(rows)}/{slots}"
    if panel.title != title:
        panel.set_title(title)
    if not rows:
        panel.write(0, "None equipped.", fg="gray")
        return
    room = panel.ih
    first = int(time.monotonic() / 3) % -(-len(rows) // room) * room
    for y, (pixels, label, cost, tone, state, marks) in enumerate(rows[first:first + room]):
        skill_panel.SkillPanel._pixels(panel, panel.ix + 1, panel.ix + y, pixels, 2)
        end = str(cost) if marks is None else skill_panel.marks(*marks)
        ink = {"ready": "white", "blocked": "#e0645c"}.get(state, skill_panel.GREY)
        panel.write(y, label[:panel.iw - len(end) - 7], fg=ink, col=5)
        panel.write(y, end, fg=ink if marks or state == "cooling" else tone,
                    col=panel.iw - len(end) - 1)


def draw_abilities(view):
    b, c, pine = view.b, view.b.clest, view.b.pine
    rows = []
    for key in view.skills.keys():
        sk = active_skills.SKILLS[key]
        ready, usable, total, left = view.skills.state(key)
        rows.append((skill_panel.square(key, 2, grey=not ready), sk.name,
                     battle_skills.sp_cost(b, sk), POWER["SP"][0],
                     "ready" if usable else "blocked" if ready else "cooling",
                     (total, left) if left else None))
    _list(view.skill_box, "Skills", rows, c.skill_slots())
    rows = []
    for name in pine.equipped_spells():
        cost = view.spells.cost(b, name)
        ready = pine.alive and pine.now("MP") >= cost
        color = skill_panel.SPELL_COLORS.get(name, skill_panel.SHIELDS) if ready else skill_panel.GREY
        rows.append(({(x, y): color for x in range(2) for y in range(2)}, name, cost,
                     POWER["MP"][0], "ready" if ready else "cooling", None))
    _list(view.spell_box, "Spells", rows, pine.spell_slots())


def draw_foe(view, e, row, col):
    """Over an enemy's head: its name, and what it is about to do."""
    import testcontent.feel as F
    st, wide = view.stage, view._size(e)[0]

    def put(y, words, fg, lead=0):
        words = words[:wide + 4]
        x = max(0, min(st.iw - len(words), col + (wide - len(words) - lead)//2 + lead))
        st.write(y, words, fg=fg, bold=True, col=x)
        return x

    aimed = e is getattr(view, "_selecting", None)
    put(row - 2, str(e.name), "yellow" if aimed or SQ._starred(e) else "white")
    move = getattr(e, "intent", None)
    if move is None:
        return
    hits = SQ.strikes(move)
    words = F.intent_name(view.b, e) or ""
    if getattr(e, "intent_target", None) is view.b.pine and hits:
        words += " > Pine"
    x = put(row - 1, words, "red" if hits else "magenta", lead=3)
    st.art.append({"kind": "icon_at", "x": x - 2.5, "y": row - 1,
                   "picture": "Buff/Attack up" if hits else "Buff/Cooldown"})


# ---- the enemy panel (HP is under each enemy, so it isn't repeated here)
def foe_shown(view):
    """The enemy the panel is about, or None for an overview of all."""
    foes = view.b.enemies
    aimed = getattr(view, "_selecting", None)
    if any(e is aimed for e in foes):
        return aimed
    return foes[0] if len(foes) == 1 else None


def draw_foes(view):
    import testcontent.feel as F
    p, b = view.foes, view.b
    p.clear_content()
    e, aimed = foe_shown(view), getattr(view, "_selecting", None)
    skill = next((f.skill for f in b.enemies if getattr(f, "skill", None)), None)
    alive = sum(f.alive for f in b.enemies)
    title = "Target" if e is not None and e is aimed else skill or (
        "Enemy" if e is not None else f"Enemies {alive}/{len(b.enemies)}")
    if p.title != title:
        p.set_title(title)
    single = e is not None

    def head(e, row):
        fg = "gray" if not e.alive else "yellow" if e is aimed or SQ._starred(e) else "white"
        level = "defeated" if not e.alive else f"Lv {e.level}" if single else ""
        p.write(row, str(e.name)[:p.iw - len(level) - 1], fg=fg, bold=e.alive)
        p.write(row, level, fg="gray", align="right")

    def move(e, row):
        key = getattr(e, "intent", None)
        if key is None:
            return
        hits = SQ.strikes(key)
        words = (F.intent_name(b, e) or "") + (
            " > Pine" if hits and getattr(e, "intent_target", None) is b.pine else "")
        p.write(row, "Next: ", fg="gray")
        p.write(row, words[:p.iw - 6], fg="red" if hits else "magenta", bold=True, col=6)

    if e is None:
        each = 3 if len(b.enemies) <= 3 else 2          # a free row between them
        foes = sorted(b.enemies, key=lambda e: not e.alive) if len(b.enemies) > 4 else b.enemies
        for i, e in enumerate(foes[:4]):
            head(e, i * each)
            if e.alive:
                move(e, i * each + 1)
        return
    head(e, 0)
    if not e.alive:
        return
    p.write(1, "  ".join(f"{word} {view.stat(e, name):g}" for word, name in
                         (("ATK", "atk"), ("DEF", "defense"), ("SPD", "spd"))))
    facts = [f"EVA {view.stat(e, 'evasion'):g}", f"RES {view.stat(e, 'resistance'):g}%"]
    if "SP" in e.stats:
        facts.append(f"SP {e.now('SP')}/{e.most('SP')}")
    p.write(2, "  ".join(facts)[:p.iw])
    move(e, 3)
    lines = _move_words(p, e)            # two rows of it, in turns if it is longer
    first = int(time.monotonic() / 3) % max(1, -(-len(lines) // 2)) * 2
    for i, line in enumerate(lines[first:first + 2]):
        p.write(4 + i, line, fg="gray")
    _foe_marks(view)


def _move_words(panel, e):
    """What the enemy's next skill does, in rows."""
    from testcontent import enemies as E
    does = E.SKILLS.get(getattr(e, "intent", None))
    return textwrap.wrap(does.desc, panel.iw) if does is not None else []


def _foe_marks(view, art=None):
    """The shown enemy's statuses, in the rows its next move leaves free: a
    picture each, with its name if all of them fit. Writes the words, or adds
    the pictures to art."""
    p, e = view.foes, foe_shown(view)
    if e is None or not e.alive:
        return
    row = 4 + min(2, len(_move_words(p, e)))
    room, rows = p.iw, p.ih - row
    said = []
    for m in view.marks(e):
        number = m.top or m.bottom
        said.append((m, f"{m.name} {number}".strip(), number))
    widths = [len(name) + 3 for _, name, _ in said]
    named = len(_flow(widths, room)) <= rows
    fits = max(1, (room + 2) // 5) * rows
    if not named and len(said) > fits:
        pages = -(-len(said) // fits)
        first = int(time.monotonic() / status_icons.PAGE_TIME) % pages * fits
        said = said[first:first + fits]
    lines = _flow(widths if named else [3] * len(said), room)
    said = iter(said)
    for i, cols in enumerate(lines):
        for col, (m, name, number) in zip(cols, said):
            if art is None:
                p.write(row + i, name if named else number, fg=m.fg, col=col + 3)
            else:
                art.append({"kind": "icon_at", "status": m.name, "x": 1 + col, "y": 1 + row + i})


def _flow(widths, room):
    """Where things of these widths start, line by line."""
    lines, at = [], room + 1
    for w in widths:
        if at + w > room:
            lines.append([])
            at = 0
        lines[-1].append(at)
        at += w + 2
    return lines


def foes_art(view):
    out = [{"kind": "paper"}]
    _foe_marks(view, out)
    return out
