"""Declare a complete squad turn, then resolve it without further input."""
from dataclasses import dataclass
from pathlib import Path
import time

import active_skills
import battle_skills
import combat
import tui
from . import battlehud, squads as SQ


@dataclass
class Declaration:
    actor: object
    choice: object
    target: object = None
    skill: str = None
    sp: int = 0


def spell_cost(b, name):
    from . import fatten
    if name in fatten.RUNE_SPELLS:
        return max(0, combat.SPELLS[name]["mp"] - max(0, fatten._rank(b.game, name)-1))
    return combat.SPELLS[name]["mp"]


def key_for(i):
    return str((i+1) % 10)


class _EndBattle(Exception):
    """Leave nested command and target menus without committing a turn."""


def speed_cheat(b):
    """Clest gets the speed bonus in every round. Stays on from battle to
    battle until it is switched off or the game is closed; never saved."""
    return getattr(b.game, "speed_cheat", False)


def battle_cheats(view):
    b = view.b
    if b.result is not None:
        return
    cols, rows = view.scr.size()
    w, h = min(28, cols), 6
    fast = speed_cheat(b)
    options = [tui.Option("Win", lambda: -2),
               tui.Option("Run", lambda: -3),
               tui.Option("Fill Every Bar", lambda: -4),
               tui.Option(f"Speed Every Turn: {'On' if fast else 'Off'}", lambda: -5)]
    choice = tui.Menu(view.scr, (cols-w)//2, max(0, (rows-h)//2), w, h,
                      options, title="Battle Cheats", border="round",
                      border_color="yellow", escape_returns=-1).run()
    if choice == -4:
        for ally in (b.clest, b.pine):
            for stat in ("HP", "SP", "MP"):
                ally.change(stat, ally.most(stat))
        view._refilled = True       # (choose() opens its menu again: more can be afforded now)
        view.draw()
    elif choice == -5:
        b.game.speed_cheat = not fast
    elif choice in (-2, -3):
        if choice == -2:
            for enemy in b.enemies:
                enemy.change("HP", -enemy.now("HP"))
            tui.sfx("victory")
        b.result = "win" if choice == -2 else "run"
        raise _EndBattle()


class DeclarationMenu(tui.Menu):
    def __init__(self, view, *args, **kwargs):
        self.view = view
        self.seek_submenu = {}
        self.ui_hints = ["1-9/0 seek", "F fast" if not getattr(view, "fast_playout", False) else "F normal"]
        super().__init__(*args, **kwargs)

    def run(self):
        try:
            return super().run()
        except _EndBattle:
            self.close()
            raise

    def handle_key(self, k):
        if k == "f1":
            battle_cheats(self.view)
            return -2 if getattr(self.view, "_refilled", False) else True
        if k in self.seek_submenu:
            row, open_at = self.seek_submenu[k]
            self.index = row
            self.draw()
            if not self.options[row].enabled:
                tui.sfx("error")
                return True
            tui.sfx("select")
            result = open_at()
            return result if result is not None else True
        if k == "f":
            self.view.toggle_fast()
            self.ui_hints[-1] = "F normal" if self.view.fast_playout else "F fast"
            from . import ui
            ui._show_hints(self)
            self.draw()
            return True
        if k == "f6":
            self.view.stats_panel()
            return True
        return super().handle_key(k)


def choose(view, actor, previous):
    """One declaration, including its target. Esc returns to the prior pick."""
    b = view.b
    rooted = b.statuses.has(b.clest, "Rooted")
    view._refilled = False
    view._choosing = actor
    view.draw()
    view._turn_cue(actor) if hasattr(view, "_turn_cue") else None
    picked = []
    shortcuts = {}

    def clear_focus(committed=False):
        from . import ui
        if committed or getattr(view, "_choosing", None) is not None or getattr(view, "_selecting", None) is not None:
            with view.scr.lock:
                if committed:
                    ui.hide_declaration_menus(view)
                view._choosing = view._selecting = None
                view.draw()
                view.scr.render()

    def done(choice, target=None, skill=None):
        picked.append(Declaration(actor, choice, target, skill))
        clear_focus(committed=True)
        return -2

    def target_choice(choice, label, ally=False, skill=None):
        who = view.pick_sprite(ally, label, clear_focus=True)
        if who is None:
            return -2 if view._refilled else None
        return done(choice, who, skill)

    def ability_menu(title, color, opts, initial):
        opts.append(tui.Option("Back", lambda: -1))
        h = len(opts) + 2
        submenu = DeclarationMenu(view, view.scr, 0, 0, 1, 1, opts,
                                  title=title, border="round", border_color=color,
                                  layout=view._popup(6, 9, 28, h), desc_panel=view._info())
        # Disabled skills already explain the restriction in the info panel.
        submenu.show_error_hint = title != "Skill"
        submenu.hotkeys = {key_for(i): i for i in range(len(opts) - 1)}
        if initial is not None:
            submenu.index = initial
        submenu.run()
        return -2 if picked or view._refilled else None

    options = []
    if actor is b.pine:
        names = b.pine.equipped_spells()

        def spells(initial=None):
            opts = []
            for i, name in enumerate(names):
                cost = spell_cost(b, name)
                sp = combat.SPELLS[name]
                def cast(name=name):
                    if name in SQ.ALLY_SPELLS:
                        return target_choice(("spell", name), name, ally=True)
                    if name in {"Sap", "Snare", "Drain"}:
                        return target_choice(("spell", name), name)
                    return done(("spell", name))
                opts.append(tui.Option(f"{key_for(i)} {name}", cast,
                                       desc=f"{name}  {cost} MP",
                                       details=sp.get("desc", ""),
                                       enabled=b.pine.now("MP") >= cost))
            return ability_menu("Spell", "cyan", opts, initial)

        affordable = any(b.pine.now("MP") >= spell_cost(b, name) for name in names)
        reason = "Not enough MP." if names else "No spells equipped."
        options.append(tui.Option("Spell", spells, enabled=affordable,
                                  desc="Choose an equipped spell." if affordable else reason,
                                  details="Use 1-9/0 to seek a spell." if affordable else ""))
        for i in range(len(names)):
            shortcuts[key_for(i)] = (0, lambda i=i: spells(i))

        def items():
            from .inventory import battle_inventory
            def targeted(kind, name, ally=False, enemy=False):
                def select():
                    if kind == "item" and set(SQ.item_effect(name)) == {"sp"}:
                        return done((kind, name), b.clest)      # (Pine has no SP to fill)
                    if ally or enemy:
                        return target_choice((kind, name), name, ally="all" if ally and enemy else ally)
                    return done((kind, name))
                return select
            battle_inventory(view, targeted)
            return -2 if picked or view._refilled else None
        from .inventory import battle_items
        supplies = battle_items(b)
        stake = any(o.name == "Resin Stake" for o in supplies)
        inventory = tui.Option("Inventory", items, enabled=bool(supplies),
                               desc="Use a battle item." if supplies else "No usable battle items.")
        inventory.fade = stake
        options += [inventory,
                    tui.Option("Wait", lambda: done(("wait",)), desc="Do nothing."),
                    tui.Option("Run", lambda: done(("run",)), enabled=b.can_run and not rooted,
                               desc="Rooted. Cannot escape." if rooted else "Try to escape together.")]
        title, color = "Pine", "cyan"
    else:
        cost = b.attack_cost()
        options.append(tui.Option("Attack", lambda: target_choice(combat.ATTACK, "Attack"),
                                  enabled=b.can_attack(),
                                  desc=f"Attack  {cost-1}-{cost+1} SP",
                                  details=view.attack_preview() if hasattr(view, "attack_preview") else ""))
        keys = list(b.clest.equipped())

        def problem(key):
            skill = active_skills.SKILLS[key]
            duplicate = any(d.skill == key for d in previous) and (
                battle_skills.cooldown(b, skill) > 0 or skill.once_per_battle)
            return "Already declared." if duplicate else b.skill_problem(key)

        def skills(initial=None):
            opts = []
            for i, key in enumerate(keys):
                skill = active_skills.SKILLS[key]
                issue = problem(key)
                cost = battle_skills.sp_cost(b, skill)
                desc = f"{skill.name}  {cost} SP"
                if issue:
                    desc += "\n" + issue

                def use(key=key, skill=skill):
                    if skill.power is not None or key == "r_hunters_mark":
                        return target_choice(combat.SKILL, skill.name, skill=key)
                    return done(combat.SKILL, skill=key)

                opts.append(tui.Option(f"{key_for(i)} {skill.name}", use,
                                       desc=desc, details=skill.details(summary=True),
                                       enabled=issue is None))
            return ability_menu("Skill", "yellow", opts, initial)

        issues = [problem(key) for key in keys]
        available = None in issues
        reason = "No skills equipped."
        if issues and not available:
            reason = " ".join(dict.fromkeys(issues))
        options.append(tui.Option("Skill", skills, enabled=available,
                                  desc="Choose an equipped skill." if available else reason,
                                  details="Use 1-9/0 to seek a skill." if available else ""))
        for i in range(len(keys)):
            shortcuts[key_for(i)] = (1, lambda i=i: skills(i))
        options.append(tui.Option("Defend", lambda: done(combat.DEFEND), enabled=b.can_defend(),
                                  desc=f"Brace. +{combat.DEFEND_SP} SP."))
        if not b.pine.alive:
            options.append(tui.Option("Help Pine", lambda: done(SQ.HELP), desc="Revive Pine."))
        options.append(tui.Option("Run", lambda: done(combat.RUN), enabled=b.can_run and not rooted,
                                  desc="Rooted. Cannot escape." if rooted else "Try to escape together."))
        title, color = ("Clest +1" if any(d.actor is actor for d in previous) else "Clest"), "yellow"
    menu = DeclarationMenu(view, view.scr, 0, 0, 1, 1, options,
                           title=title, layout=view._cmd_layout(len(options)),
                           border="round", border_color=color, desc_panel=view._info(),
                           escape_returns=-1, fade=any(o.fade for o in options))
    menu.show_error_hint = False  # The Info panel already explains disabled commands.
    menu.seek_submenu = shortcuts
    # Store the command identity rather than just the index: Help Pine can
    # appear/disappear without moving the remembered Run/Defend selection.
    memory = getattr(view, "_command_memory", None)
    if memory is None:
        memory = view._command_memory = {}
    remembered = memory.get(actor.name)
    if remembered is not None:
        menu.index = next((i for i, opt in enumerate(options)
                           if opt.label == remembered), menu.index)
    try:
        menu.run()
    finally:
        memory[actor.name] = options[menu.index].label
        clear_focus()
    if not picked:
        return choose(view, actor, previous) if view._refilled else None
    d = picked[0]
    return price(b, d)


def price(b, d):
    if d.choice == combat.ATTACK:
        d.sp = min(b.clest.now("SP"), max(0, b.attack_cost() + b.rng.randint(-1, 1)))
    elif d.choice == combat.SKILL:
        d.sp = battle_skills.sp_cost(b, active_skills.SKILLS[d.skill])
    return d


def resolve(b, declarations, bonus=None, after=lambda: None):
    """One full round. Costs are committed already; dead targets never retarget.

    Normal actors sort by SPD (stable ties). Bonus action follows the owner's
    first action immediately and doesn't grant an extra round tick.
    """
    grouped = {}
    for d in declarations:
        grouped.setdefault(d.actor, []).append(d)
    stake = any(d.choice == ("item", "Resin Stake") for d in grouped.get(b.pine, []))
    for actor in b.order_of_turns():
        if b.result or not actor.alive:
            continue
        if actor is b.clest and stake:
            # Spend the turn silently, including its bonus, and tick own-turn statuses.
            for pick in grouped.get(actor, []):
                actor.change("SP", pick.sp)
            b.end_turn(actor)
            continue
        actions = grouped.get(actor, []) if actor in (b.clest, b.pine) else [None]
        if (actor is bonus and actor not in (b.clest, b.pine)
                and not getattr(actor, "constriction_pending", False)):
            actions += [None]
        view = getattr(b, "fx", None)
        if actor is not b.pine and b.statuses.has(actor, "Stunned"):
            # Resolve one skipped turn so stun expires only after forfeiting both actions.
            if actor is b.clest:
                for pick in actions:
                    actor.change("SP", pick.sp)
                actions = [Declaration(actor, combat.DEFEND)]
            else:
                actions = [None]
        pair = (actor is bonus and len(actions) == 2 and hasattr(view, "flush_basic")
                and (all(d.choice == combat.ATTACK for d in actions) if actor is b.clest
                     else getattr(actor, "intent", None) == "attack"))
        for n, d in enumerate(actions):
            if b.result or not actor.alive:
                break
            b._resolution_target = d.target if d and d.target in b.enemies else None
            b._declared_targeted = bool(b._resolution_target)
            b._prepaid_sp = bool(d and actor is b.clest)
            b._bonus_action = n > 0
            b._chain_lead = pair and n == 0
            b._animation_skill = d.skill if d else None
            b._animation_spell = (d.choice[1] if d and actor is b.pine
                                  and d.choice[0] == "spell" else None)
            if pair and n and actor is not b.clest and actor.intent != "attack":
                view.flush_basic()
            try:
                if actor is b.pine:
                    act = d.choice if d else ("wait",)
                    b._pine_declaration = (*act, d.target) if len(act) == 2 else act
                    b.play_turn(actor)
                elif actor is b.clest:
                    b.pending_skill = d.skill
                    b.play_turn(actor, lambda: d.choice)
                else:
                    b.play_turn(actor)
            finally:
                b._chain_lead = False
                b._animation_skill = b._animation_spell = None
                b._resolution_target = None
                b._declared_targeted = b._prepaid_sp = b._bonus_action = False
                b._pine_declaration = None
                b.pending_skill = None
            if pair and view.queued_basic:
                if (not n and not b.result and actor.alive and b.clest.alive and b.pine.alive
                        and any(e.alive for e in b.enemies)):
                    continue
                view.flush_basic()
            after()
            # A new hold cannot tick in the bonus slot of its opening round.
            if (getattr(actor, "constriction_pending", False) or not b.clest.alive
                    or not any(e.alive for e in b.enemies)):
                break
    if b.result is None:
        b.end_round()
        after()


def run(view):
    b = view.b
    view.fast_playout = getattr(b.game, "fast_playout", False)
    view.automatic = True
    def pending_cheat():
        if getattr(view, "_cheat_pending", False):
            view._cheat_pending = False
            battle_cheats(view)

    def after():
        view.draw()
        view.check_result()
        pending_cheat()
    try:
        for line in b.opening_lines:
            text, color = line if isinstance(line, tuple) else (line, combat.THEIRS)
            view.say(text, "alert", color)
        if getattr(b.enemy, "skill", None):
            view.say(f"{b.enemy.name}\n{b.enemy.skill}!", "alert", combat.THEIRS)
        elif not b.opening_lines:
            view.say(f"{b.enemy.name}\nblocks the way!", "alert", combat.THEIRS)
        b.opening_effects()
        after()
        if b.opening == "ambush" and b.result is None:
            b.play_turn(b.enemy)
            after()
        while b.result is None:
            pending_cheat()
            bonus, b.extra = b.extra, None
            if speed_cheat(b):
                bonus = b.clest
            actors = [b.pine] if b.pine.alive else []
            if not b.statuses.has(b.clest, "Stunned"):
                actors.extend([b.clest] * (2 if bonus is b.clest else 1))
            picks = []
            view.automatic = False
            try:
                while len(picks) < len(actors):
                    d = choose(view, actors[len(picks)], picks)
                    if speed_cheat(b) and bonus is not b.clest:     # (switched on just now: this round counts too)
                        bonus = b.clest
                        if b.clest in actors:
                            actors.append(b.clest)
                    if d is None:
                        if picks:
                            old = picks.pop()
                            b.clest.change("SP", old.sp)
                            view.draw()
                        continue
                    b.clest.change("SP", -d.sp)
                    picks.append(d)
                    if d.choice == ("item", "Resin Stake"):
                        break
                    view.draw()
            except BaseException:
                for d in picks:
                    b.clest.change("SP", d.sp)
                raise
            # Last declaration commits; don't show a second confirmation.
            view._choosing = None
            view.automatic = True
            if getattr(view, "hd", False):
                speed_push(view)
            resolve(b, picks, bonus, after)
            if speed_cheat(b) and b.result is None and b.clest.alive:
                b.extra = b.clest
            if b.extra and b.result is None:
                b.announce_extra(b.extra)
        return b.result
    except _EndBattle:
        return b.result
    finally:
        view.automatic = False
        view._choosing = None
        b.finish()


SWOOP = 1.6                  # seconds the card takes from side to side
PUSH = .45                   # seconds the round waits for the speed bar's wave


def speed_push(view):
    """The round is confirmed: a wave pushes the speed bar to where the round
    will bring it. The window draws the wave (window/art.py)."""
    before = battlehud.speed_state(view)
    view.speed_ahead, view.speed_spent = True, False
    view.tip += 1
    with view.scr.lock:
        view.infop.show()
        view.draw()
        view.scr.render()
    if battlehud.speed_state(view)[:2] != before[:2]:
        view.playout_wait(PUSH)


def speed_swoop(view, who):
    """In the game's own window: a card flies across the fight, from Clest's
    side or from the enemies'. The window draws it (window/art.py)."""
    scr, clest = view.scr, who is view.b.clest
    tui.sfx("speed" if clest else "speed_foe")
    layer = tui.Layer(0, 0, *scr.size())
    card = {"kind": "swoop", "over": True, "at": 0.0, "way": 1 if clest else -1,
            "fg": "#62ff91" if clest else "#ff536d", "name": str(who.name),
            "cells": view._cells(who),
            "logo": str(Path(__file__).resolve().parent.parent / "images" / "speedBoost.png")}
    layer.art = [card]
    bar = None
    if view.b.extra is who and view.speed_bar.art:
        # The bar comes along above the dark, and empties as the card flies by.
        at = view.speed_bar
        bar = dict(at.art[0], over=True, x=at.x, y=at.y, drain=0.0)
        layer.art.append(bar)
        view.speed_carded, at.art = True, None
    scr.add(layer)
    try:
        scr.render()
        while card["at"] < 1:
            start = time.monotonic()
            view.playout_wait(.012)
            passed = (time.monotonic() - start) * getattr(view, "playout_rate", 1)
            card["at"] = min(1, card["at"] + max(.012, passed) / SWOOP)
            if bar:
                bar["drain"] = max(0, min(1, (card["at"]-.3) / .45))
    finally:
        scr.remove(layer)
        if bar:
            view.speed_carded, view.speed_spent = False, True
            view.draw()
        scr.render()


def speed_notice(view, who):
    """Open a bordered center slit, hold the title, then close the slit."""
    if getattr(view, "hd", False):
        return speed_swoop(view, who)
    import pixelart
    b, scr = view.b, view.scr
    player = who is b.clest
    ink = "#62ff91" if player else "#ff536d"
    tui.sfx("speed" if player else "speed_foe")
    try:
        img = pixelart.load(str(Path(__file__).resolve().parent.parent / "images" / "speedBoost.png"))
    except (OSError, ValueError):
        img = None
    cells = None
    if img:
        overlay = pixelart.PixelImage(img.width, img.height,
            [[(98,255,145,p[3]) if player else (255,83,109,p[3]) for p in row] for row in img.pixels])
        cells = pixelart.to_cells(overlay, "color", transparent_bg=tui.INHERIT)
    layer = scr.add(tui.Layer(0, 0, *scr.size()))

    def draw_slice(step):
        w, h = scr.size()
        band = min(h, 1 + 2*step)
        y = (h-band)//2
        with scr.lock:
            if (layer.w, layer.h) != (w, h):
                layer.resize(0, 0, w, h)
            layer.clear()
            layer.spotlight = (0, y, w, band, 1 - 0.65 * step / 4)  # dim to 35%, never black
            for r in range(y, y+band):
                layer.put(0, r, " "*w, bg="#000000")
            if band >= 7:
                if cells:
                    layer.blit(max(0, (w-img.width)//2), y+(band-4)//2, cells)
                else:
                    layer.put(max(0,(w-11)//2), y+1, "Speed Boost", fg=ink, bg="#000000")
                name = str(who.name)
                layer.put(max(0,(w-len(name))//2), y+band-2, name, fg=ink, bg="#000000", bold=True)
            for r in {y, y+band-1}:
                layer.put(0, r, "\u2501"*w, fg=ink, bg="#000000", bold=True)
            scr.render()

    try:
        for step in range(4):
            draw_slice(step)
            view.playout_wait(0.045)
        draw_slice(4)
        view.playout_wait(1.25)
        for step in range(3, -1, -1):
            draw_slice(step)
            view.playout_wait(0.045)
    finally:
        scr.remove(layer)
        scr.render()
