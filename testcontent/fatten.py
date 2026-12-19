"""
fatten.py - [TEST] the owner's "fatten up" plan (readme/21_fatten_plan.txt).

"It doesn't have to be perfectly balanced. It needs to be FUN and
SATISFYING. Let growth pay off." Every area hands you the answer to its
own problem; bosses and minibosses HURT and need preparing for.

Built in steps; each section below says which step it is. All numbers
are PLACEHOLDER, all names DRAFT.
"""

import combat
import lotus
import weapons

from testcontent import enemies as E

_orig = {}


# ====================================================== 1. FIGHT SHAPE
# Regular fights longer and steadier: in every area with a level band
# (not the Lush Expanse tutorial) ordinary enemies get more HP and a bit
# less ATK, on top of BAND_SCALE. Aim: ~5-8 rounds a fight, so heals,
# debuffs and skills have time to matter.
REGULAR_HP, REGULAR_ATK = 1.4, 1.0        # Step B: ATK was 0.85

# No single turn of an ordinary (non-starred) enemy may take more than
# this share of Clest's max HP: no more one-shots from Crag Hawks, Lurker
# pounces or Spore Puff pops. Bosses are exempt: they should hurt.
BURST_CAP = 0.4           # Step B: was 0.35

# Levels count: each enemy level above its lowest adds this on top of the
# base game's +2 ATK / +6 HP (was 2 / 6, so +5 ATK / +16 HP a level now).
LEVEL_ATK, LEVEL_HP = 3, 10

# Pine's level-up (was +5 HP / +3 MP).
PINE_LEVEL_GAIN = {"HP": 8, "MP": 5}

# Bosses and minibosses (starred) are preparation checks: tougher, and
# each has a signature mechanic that its area's answer counters.
BOSS_HP, BOSS_ATK = 1.8, 1.3              # Step B: was 1.5 / 1.2
BOSS_SCALE = {"Bandit Chief": (1.5, 1.2)}    # the first gate: a little less (was 1.2 / 1.1),
                                             # but two of his men fight with him (squads.ADDS)


def make_enemy(name, rng, levels=None):
    f = _orig["make_enemy"](name, rng, levels)
    info = combat.ENEMIES.get(name, {})
    if info.get("starred"):
        hp_x, atk_x = BOSS_SCALE.get(name, (BOSS_HP, BOSS_ATK))
    elif levels:
        hp_x, atk_x = REGULAR_HP, REGULAR_ATK
    else:
        return f
    f.atk = round(f.atk * atk_x)
    hp = f.stats["HP"]
    hp[0] = hp[1] = round(hp[1] * hp_x)
    return f


def _starred(b):
    return bool(combat.ENEMIES.get(b.enemy.name, {}).get("starred"))


def _cap_fn(game):
    """mod combat.hp_loss: trims an ordinary enemy's hit so its whole turn
    takes at most BURST_CAP of the target's max HP (Clest or Pine)."""
    def cap(value, ctx):
        b = getattr(game.mods, "_fat_battle", None)
        if b is None or value <= 0 or ctx.get("kind") not in ("attack", "skill") \
                or ctx.get("attacker") != b.enemy.name or _starred(b):
            return value
        target = {b.clest.name: b.clest, b.pine.name: b.pine}.get(ctx.get("defender"))
        if target is None:
            return value
        turn = b.__dict__.setdefault("_fat_turn", {})
        room = max(0, weapons.floor(target.most("HP") * BURST_CAP) - turn.get(target.name, 0))
        value = min(value, room)
        turn[target.name] = turn.get(target.name, 0) + value
        return value
    return cap


def _ensure_cap(game):
    """The burst cap goes on before any other HP-loss mod of this plan
    (mods aren't saved: re-added after a load)."""
    if not getattr(game.mods, "_fat_cap", False):
        game.mods._fat_cap = True
        game.mods.add("combat.hp_loss", fn=_cap_fn(game), source="fatten:burst_cap")


def damage(self, attacker, defender, base, kind="attack", crit=False, pierce=False):
    enemy = getattr(self, "enemy", None)
    # Saltwind Hermit's Shell Fortress: 40% less damage unless its shell
    # is cracked (Exposed: Shatter, Shell Crack, Salt Oil)
    if defender is enemy and enemy.name == "Saltwind Hermit" and \
            kind in ("attack", "skill") and not self.statuses.has(enemy, "Exposed"):
        base = base * 0.6
    game = self.game
    _ensure_cap(game)
    game.mods._fat_battle = self
    return _orig["damage"](self, attacker, defender, base, kind, crit, pierce)


def play_turn(self, fighter, *a, **k):
    self._fat_turn = {}
    combat.REGEN_PER_STACK = regen_per_stack(self.game)
    return _orig["play_turn"](self, fighter, *a, **k)


# ---- boss signatures (each one's counter is its area's answer)
DOTS = ("Burning", "Poisoned", "Bleeding")
OVERGROWTH = 0.06          # Old Bramblehide heals this share each round...


def end_round(self):
    """...unless something keeps it hurting (Burning, Poisoned, Bleeding:
    Venom Jab, Spark Strike, oils, Ember Flask)."""
    e = self.enemy
    if e.name == "Old Bramblehide" and e.alive and self.result is None and \
            not any(self.statuses.has(e, s) for s in DOTS):
        got = self.heal(e, weapons.floor(e.most("HP") * OVERGROWTH), "Overgrowth")
        if got:
            self.say(f"Overgrowth\n{e.name} +{got} HP", "heal", E.RED)
    _round_mp(self)
    _passive_round(self)
    return _orig["end_round"](self)


def _boss_skills():
    S = E.SKILLS
    # Mire Queen: stronger poison (answer: Bog Tonic, Antidote Salts, Soothe)
    def toxic_bloom(b, skill):
        b.say(f"{skill.name}!\nToxic spores fill the air.", "alert", E.RED)
        E.inflict(b, "Poisoned", b.clest, 3, "round", stacks=2, dmg=5)
    S["toxic_bloom"].do = toxic_bloom
    S["toxic_bloom"].desc = "Poisoned x2 (5/round per stack)."

    def swallow(b, skill):
        e = b.enemy
        if E.strike(b, skill, 1.0) is not None:
            got = b.heal(e, weapons.floor(e.most("HP") * 0.20), skill.name)
            if got:
                b.say(f"{e.name}\ngulps, +{got} HP", "heal", E.RED)
    S["swallow"].do = swallow
    S["swallow"].desc = "Below 50% HP: 100% ATK hit; heals 20% max HP if it lands."

    # Saltwind Hermit: can't clamp shut with a cracked shell
    clamp_when = S["clamp_shut"].when
    S["clamp_shut"].when = lambda b, e: clamp_when(b, e) and not b.statuses.has(e, "Exposed")

    # Windworn Roc: a stronger tailwind that a slow can break
    # (answer: Snare, Sap Snare, Haste)
    S["tailwind"].do = E._self("Hasted", 4, "rides the wind. SPD +6!", spd=6)
    S["tailwind"].when = lambda b, e: not b.statuses.has(e, "Hasted") and \
        not b.statuses.has(e, "Slowed")
    S["tailwind"].desc = "SPD +6 for 4 turns (not while Slowed)."

    # Cinder Matron: hotter fire (answer: Cinder Guard, Ash Balm)
    def firestorm(b, skill):
        if E.strike(b, skill, 1.2) is not None and b.clest.alive:
            E.inflict(b, "Burning", b.clest, 3, "round", dmg=5)
    S["firestorm"].do = firestorm
    S["firestorm"].desc = "120% ATK; Burning 5/round."

    # Caldera Drake: a breath that can end a careless fight
    # (answer: Brace, Scale Ward, Renew, Ward)
    def fire_breath(b, skill):
        if E.strike(b, skill, 1.6, pierce=True) is not None and b.clest.alive:
            E.inflict(b, "Burning", b.clest, 3, "round", dmg=6)
    S["fire_breath"].do = fire_breath
    S["fire_breath"].desc = "160% ATK ignoring DEF; Burning 6/round."


SIGNATURES = {   # shown in the bestiary / for docs
    "Bandit Chief": "Ambush and Enrage. Answer: heals, Defend, Stone Skin.",
    "Old Bramblehide": "Overgrowth heals 6%/round unless it is Burning, Poisoned or Bleeding.",
    "Saltwind Hermit": "Shell Fortress: 40% less damage until its shell is cracked (Exposed).",
    "Mire Queen": "Poison 5/round x2 and a 20% swallow heal. Answer: cures.",
    "Windworn Roc": "Tailwind SPD +6; a Slow breaks it.",
    "Cinder Matron": "Burning 5/round. Answer: fire resistance.",
    "Caldera Drake": "Fire Breath 160% ignoring DEF. Answer: Brace, barriers.",
}


# ====================================================== 2. HEALING AND MP
# Small heals everywhere: one battle heal per area tier, made from that
# area's own materials, plus MP drinks for Pine. Brewed on the crafting
# screen like the other brews (discovered by holding every ingredient).
# name: (rarity, description, effect, recipe). Effects as in
# items.BATTLE_EFFECTS, plus "mp": MP restored to Pine.
BREWS = {
    # Lush Expanse / Looming Forest
    "Herb Poultice": ("Common", "Crushed grass in a cloth wrap. Restores 15 HP.",
                      {"heal": 15}, {"Grass Essence": 2}),
    "Moss Drop": ("Common", "Glowing moss pressed into one bright drop.\n"
                  "Restores 10 MP to Pine.", {"mp": 10}, {"Glowing Moss": 2}),
    "Wisp Light Tonic": ("Uncommon", "A wisp's glow, stoppered in a vial.\n"
                         "Restores 25 MP to Pine.", {"mp": 25},
                         {"Wisp Light": 1, "Glowing Moss": 1}),
    # Mucky Swamp: poison
    "Bog Tonic": ("Common", "Lily steeped in swamp water. Restores 20 HP\n"
                  "and clears Clest's debuffs.", {"heal": 20, "cleanse": True},
                  {"Swamp Lily": 1, "Muddle Residue": 2}),
    # Charred Hillside
    "Resin Salve": ("Common", "Amber resin warmed over charcoal.\n"
                    "Restores 25 HP and adds 1 Regen.", {"heal": 25, "regen": 1},
                    {"Amber Resin": 1, "Charcoal Lump": 1}),
    # Hollowroot Weald
    "Cap Salve": ("Uncommon", "Mushroom paste, cool on the skin.\nRestores 30 HP.",
                  {"heal": 30}, {"Cap Mushroom": 2, "Glowing Moss": 1}),
    # Saltwind Coast
    "Brine Salve": ("Uncommon", "Moss packed in sea salt. Restores 35 HP\n"
                    "and adds 1 Regen.", {"heal": 35, "regen": 1},
                    {"Sea Salt": 2, "Grass Essence": 2}),
    # Sunken Fen: long fights, debuffs
    "Peat Wrap": ("Uncommon", "A warm peat bandage. Adds 3 Regen.", {"regen": 3},
                  {"Peat": 2, "Reed Fiber": 1}),
    "Fen Draught": ("Uncommon", "Toad gland cut with lily. Restores 50 HP\n"
                    "and clears Clest's debuffs.", {"heal": 50, "cleanse": True},
                    {"Toad Gland": 2, "Swamp Lily": 1}),
    # Briar Pass
    "Heather Draught": ("Uncommon", "Heather steeped strong. Restores 60 HP\n"
                        "and 10 SP.", {"heal": 60, "sp": 10},
                        {"Heather Sprig": 2, "Grass Essence": 2}),
    # Cinder Caldera
    "Imp Horn Elixir": ("Rare", "Bitter and hot. Restores 100 HP.", {"heal": 100},
                        {"Imp Horn": 1, "Sulfur": 1, "Health Potion": 1}),
    # Windworn Highlands
    "Roc Down Salve": ("Rare", "Feather down soaked in dew. Restores 100 HP\n"
                       "and adds 2 Regen.", {"heal": 100, "regen": 2},
                       {"Hawk Feather": 3, "Dewsilk": 1}),
}
BREW_MINUTES = 20

# Pine's healing: small heals (this much or less) once Clest is below half
# HP; anything once she's below a quarter (the base game's rule).
SMALL_HEAL, SMALL_BELOW, BIG_BELOW = 35, 0.5, 0.25
# Pine drinks an MP item when he can't afford his spells and Clest is OK.
MP_DRINK_ABOVE = 0.5

PINE_MP_PER_ROUND = 2        # Pine's MP comes back in battle (was 0)
REST_MP_BONUS = 0.05         # extra share of max MP per hour while resting


def regen_per_stack(game):
    """Regenerate grows with Pine: 1 HP a stack, +1 per 3 levels
    (+1 more with the Mire Patience passive)."""
    return 1 + game.pine.level // 3 + (1 if has_passive(game, "pr_mire_patience") else 0)


# Food heals a little the moment it's eaten (still not usable in battle),
# then its buff runs as before. For Pine, SP means MP.
FOOD_NOW = {"Toasted Radish": ("HP", 6), "Mud Cake": ("SP", 6),
            "Moss Broth": ("HP", 12), "Amber Candy": ("SP", 10),
            "Grilled Cap": ("HP", 10), "Kelp Crisps": ("SP", 8), "Lily Tea": ("SP", 8)}


def _content_modules(game_module):
    import sys
    mods = [m for m in (game_module, sys.modules.get("game")) if m is not None]
    return list({id(m): m for m in mods}.values())


def _install_brews(game_module):
    from testcontent import items as I
    for name, (rarity, desc, effect, needs) in BREWS.items():
        I.BATTLE_EFFECTS[name] = (rarity, desc, effect)
        I.BREW_RECIPES[name] = dict(needs)
        combat.BATTLE_ITEMS[name] = effect.get("heal", 0)
        for m in _content_modules(game_module):
            m.ITEMS[name] = ("Consumable", rarity, desc)
            if hasattr(m, "CRAFT_RECIPES"):
                m.CRAFT_RECIPES[name] = {"needs": dict(needs), "rarity": rarity,
                                         "minutes": BREW_MINUTES}
    for m in _content_modules(game_module):
        for food, (stat, n) in FOOD_NOW.items():
            if food in m.ITEMS:
                cls, rarity, desc = m.ITEMS[food]
                extra = f"Eaten: +{n} {stat} at once."
                if extra not in desc:
                    m.ITEMS[food] = (cls, rarity, desc.rstrip() + "\n" + extra)
    try:
        import tui
        tui.set_word_colors({n: tui.rarity_color(BREWS[n][0]) for n in BREWS})
    except Exception:
        pass
    # an "mp" effect goes to Pine
    orig = I.apply_effect

    def apply_effect(b, item, e, target=None):
        out = orig(b, item, e, target)
        if e.get("mp") and "MP" in b.pine.stats:
            before = b.pine.now("MP")
            b.pine.change("MP", e["mp"])
            line = f"Pine +{b.pine.now('MP') - before} MP"
            out = f"{out}\n{line}" if out else line
        return out
    I.apply_effect = apply_effect
    sp = combat.SPELLS["Regenerate"]
    sp["desc"] = ("Adds a stack of Regen to Clest. Each stack heals 1 HP at the end "
                  "of every round, +1 for every 3 of Pine's levels.")


def keeper_ai(self):
    from testcontent import items as I
    spell = _spell_ai(self)
    if spell:
        return self.cast(spell)
    c, p, bag = self.clest, self.pine, self.game.bag
    frac = c.now("HP") / max(1, c.most("HP"))
    if BIG_BELOW <= frac < SMALL_BELOW:
        small = [(e["heal"], n) for n, (_r, _d, e) in I.BATTLE_EFFECTS.items()
                 if 0 < e.get("heal", 0) <= SMALL_HEAL and bag.count(n)]
        if small:
            missing = c.most("HP") - c.now("HP")
            fits = [s for s in small if s[0] <= missing]
            return self.use_item((max(fits) if fits else min(small))[1], c)
    if frac >= MP_DRINK_ABOVE and "MP" in p.stats:
        need = max(combat.SPELLS[s]["mp"] for s in p.spells) if p.spells else 0
        if p.now("MP") < need:
            drinks = [(e["mp"], n) for n, (_r, _d, e) in I.BATTLE_EFFECTS.items()
                      if e.get("mp") and bag.count(n)]
            if drinks:
                return self.use_item(min(drinks)[1], p)
    return _orig["keeper_ai"](self)


def _extra_regen(game, share, minutes, tag):
    """Extra recovery of every bar while resting (Bedroll)."""
    for name in ("Clest", "Pine"):
        who = game.member(name)
        if not who.alive:
            continue
        for stat, (_now, top) in who.stats.items():
            key = (name, stat + "+" + tag)
            owed = game.regen_carry.get(key, 0.0) + top * share * minutes / 60
            n = int(owed)
            game.regen_carry[key] = owed - n
            if n:
                before = who.now(stat)
                who.change(stat, n)
                got = who.now(stat) - before
                if got:
                    k = (name, stat)
                    game.rest_gain[k] = game.rest_gain.get(k, 0) + got


def _round_mp(self):
    p = self.pine
    if p.alive and "MP" in p.stats and self.result is None:
        p.change("MP", PINE_MP_PER_ROUND)


def feed(self, name, food):
    lines = _orig["feed"](self, name, food)
    now = FOOD_NOW.get(food)
    if lines and now:
        who = self.member(name)
        stat, n = now
        if stat not in who.stats:
            stat = {"SP": "MP", "MP": "SP"}.get(stat, stat)
        if stat in who.stats:
            before = who.now(stat)
            who.change(stat, n)
            got = who.now(stat) - before
            if got:
                lines.insert(1, f"{name} +{got} {stat}")
    buff = _gm["module"].FOODS.get(food) if _gm["module"] else None
    if lines and buff and self.camped:
        stacks = self.buffs[name].get(buff)
        if stacks:
            lasts = _gm["module"].BUFFS[buff]["lasts"] * 60
            stacks[-1] += int(lasts * CAMP_FOOD_BONUS)
            lines.append("(eaten by the fire: lasts longer)")
    return lines


def regen(self, minutes):
    _orig["regen"](self, minutes)
    if self.resting:
        bonus = sum(e.get("rest_heal", 0) for n, (_r, _d, e, _x) in CAMP_GEAR.items()
                    if self.bag.count(n))
        if bonus:
            _extra_regen(self, bonus, minutes, "gear")
    if not self.resting or not self.pine.alive or "MP" not in self.pine.stats:
        return
    key = ("Pine", "MP+")
    owed = self.regen_carry.get(key, 0.0) + self.pine.most("MP") * REST_MP_BONUS * minutes / 60
    n = int(owed)
    self.regen_carry[key] = owed - n
    if n:
        before = self.pine.now("MP")
        self.pine.change("MP", n)
        got = self.pine.now("MP") - before
        if got:
            k = ("Pine", "MP")
            self.rest_gain[k] = self.rest_gain.get(k, 0) + got


# ============================================================== 3. REST
# Resting should feel safe once you've prepared: a lower base ambush rate,
# camp gear you carry (permanent), and repellents Pine lights at camp.
REST_AMBUSH_BASE = 0.7       # every rest's ambush chance x this

# Camp gear: crafted once, works while it's in the bag. "rest" multiplies
# the rest ambush chance; "rest_heal" adds that share of every bar per hour
# of rest (on top of the usual 5%).
CAMP_GEAR = {
    "Bedroll": ("Common", "Grass stuffed into a rolled hide.\nResting heals "
                "2% more of every bar per hour.", {"rest_heal": 0.02},
                {"Grass Essence": 4, "Wood": 2}),
    "Windbreak": ("Common", "Ironbark slats lashed into a wall against the wind.\n"
                  "Rest ambushes 30% less likely.", {"rest": 0.7},
                  {"Ironbark": 3, "Wood": 2}),
    "Ward Stones": ("Uncommon", "Warden stones set in a ring around the fire.\n"
                    "Rest ambushes 50% less likely.", {"rest": 0.5},
                    {"Rock Essence": 3, "Warden Stone": 1}),
}
TORCH_REST = 0.85            # a Resin Torch in the bag: rest ambushes x this
GEAR_MINUTES = 40

# Repellents: Pine lights one at camp. "rest": the next rest's ambush
# chance x this. "travel": travel ambushes x this for `hours`.
REPELLENTS = {
    "Smudge Stick": ("Common", "Smouldering spore dust on a stick.\nLit at camp: "
                     "the next rest's ambush chance is halved.", {"rest": 0.5},
                     {"Spore Dust": 2, "Wood": 1}),
    "Reed Smoke": ("Common", "A bundle of reeds that burns slow and sour.\nLit at "
                   "camp: travel ambushes halved for 8 hours.",
                   {"travel": 0.5, "hours": 8}, {"Reed Fiber": 2, "Charcoal Lump": 1}),
    "Heather Smoke": ("Uncommon", "Heather and charcoal. Beasts hate the smell.\n"
                      "Lit at camp: travel ambushes x0.3 for 12 hours.",
                      {"travel": 0.3, "hours": 12}, {"Heather Sprig": 2, "Charcoal Lump": 1}),
}

CAMP_FOOD_BONUS = 0.5        # food eaten at a camp lasts 50% longer
CONSUMABLE_STACK = 10        # potions, brews, repellents stack (was 1 a slot)


def _fat(game):
    s = getattr(game, "fat", None)
    if not isinstance(s, dict):
        s = game.fat = {}
    s.setdefault("smudge", 1.0)          # next rest's ambush multiplier
    s.setdefault("travel", [1.0, 0])     # [multiplier, until (clock seconds)]
    return s


def _rest_mods(game):
    """Mods for rest/travel ambushes, added once per Mods (not saved)."""
    mods = game.mods
    if getattr(mods, "_fat_rest", False):
        return
    mods._fat_rest = True

    def rest(v, ctx):
        bag = game.bag
        v *= REST_AMBUSH_BASE * _fat(game)["smudge"]
        if bag.count("Resin Torch"):
            v *= TORCH_REST
        for name, (_r, _d, e, _n) in CAMP_GEAR.items():
            if "rest" in e and bag.count(name):
                v *= e["rest"]
        return v
    mods.add("rest.vulnerability", fn=rest, source="fatten:rest")

    def travel(v, ctx):
        if ctx.get("activity") != "travel":
            return v
        mul, until = _fat(game)["travel"]
        return v * mul if game.clock.now() < until else v
    mods.add("encounter.chance", fn=travel, source="fatten:travel")


def light(game, name):
    """Pine lights a repellent. Returns a report line, or None."""
    e = REPELLENTS[name][2]
    if not game.bag.take(name):
        return None
    s = _fat(game)
    if "rest" in e:
        s["smudge"] = min(s["smudge"], e["rest"])
        return f"{name} lit. The next rest is safer."
    s["travel"] = [e["travel"], game.clock.now() + e["hours"] * 3600]
    return f"{name} lit. Travel is safer for {e['hours']} hours."


def repellent_lines(game):
    s = _fat(game)
    out = []
    if s["smudge"] < 1.0:
        out.append(f"Next rest: ambushes x{s['smudge']:g}")
    mul, until = s["travel"]
    left = until - game.clock.now()
    if left > 0:
        out.append(f"Travel: ambushes x{mul:g} for {left // 3600}h {left % 3600 // 60}m")
    return out


def _install_camp_items(game_module):
    from testcontent import items as I
    for table, cls in ((CAMP_GEAR, "Tool"), (REPELLENTS, "Consumable")):
        for name, (rarity, desc, _e, needs) in table.items():
            for m in _content_modules(game_module):
                m.ITEMS[name] = (cls, rarity, desc)
                if hasattr(m, "CRAFT_RECIPES"):
                    m.CRAFT_RECIPES[name] = {
                        "needs": dict(needs), "rarity": rarity,
                        "minutes": GEAR_MINUTES if table is CAMP_GEAR else BREW_MINUTES}
    try:
        import tui
        tui.set_word_colors({n: tui.rarity_color(v[0])
                             for n, v in {**CAMP_GEAR, **REPELLENTS}.items()})
    except Exception:
        pass


def rest_screen(self):
    """GameScreen.rest: the smudge is used up by the rest."""
    try:
        return _orig["rest_screen"](self)
    finally:
        _fat(self.game)["smudge"] = 1.0


def pine_menu(self):
    """Camp > Pine: what Pine can do at the fire (repellents for now;
    oils and bags come with steps 4 and 5)."""
    gm = _gm["module"]
    tui = gm.tui
    g = self.game

    def lighter(name):
        def run():
            line = light(g, name)
            if line:
                tui.sfx("heal")
                tui.report(self.scr, [line] + repellent_lines(g), title="Pine")
                g.save_now()
                self.refresh()
            return -1
        return run

    def repellents():
        opts = [tui.Option(f"{n} x{g.bag.count(n)}", lighter(n), desc=REPELLENTS[n][1].split("\n")[0],
                           details=REPELLENTS[n][1].split("\n", 1)[-1])
                for n in REPELLENTS if g.bag.count(n)]
        if not opts:
            opts = [tui.Option("(none)", lambda: -1, desc="No repellents in the bag.",
                               details="Pine can craft them once you know the recipe.")]
        opts.append(tui.Option("Back", lambda: -1, desc="Never mind."))
        tui.Menu(self.scr, 8, 9, 20, len(opts) + 2, opts, title="Repellents",
                 border_color="green", layout=self.popup_layout(8, 9, 20, len(opts) + 2),
                 desc_panel=self.info).run()
        return gm.REBUILD

    status = repellent_lines(g) or ["No repellent burning."]
    opts = [tui.Option("Repellents", repellents, desc="Light something to keep beasts away.",
                       details="\n".join(status))]
    opts += _pine_extra(self)
    opts.append(tui.Option("Back", lambda: -1, desc="Leave Pine be."))
    tui.Menu(self.scr, 8, 9, 18, len(opts) + 2, opts, title="Pine", border_color="cyan",
             layout=self.popup_layout(8, 9, 18, len(opts) + 2), desc_panel=self.info).run()
    return gm.REBUILD


def _pine_extra(screen):
    """More entries for Pine's camp menu (steps 4 and 5 add theirs)."""
    return [o for o in (f(screen) for f in PINE_MENU_EXTRA) if o is not None]


PINE_MENU_EXTRA = []


def camp_screen(self):
    """GameScreen.camp, with a "Pine" entry (repellents, later oils and
    bags). Building a camp works as before."""
    gm = _gm["module"]
    g = self.game
    if not g.camped:
        return _orig["camp_screen"](self)
    tui = gm.tui
    tui.Menu(self.scr, 6, 8, 18, 8, title="Camp", border_color="cyan",
             layout=self.popup_layout(6, 8, 18, 8),
             desc_panel=self.info, options=[
                 tui.Option("Cook", self.cook,
                            desc="Pine cooks with what you have.",
                            details="Raw things in, food out. "
                                    "Each recipe has its own time."),
                 tui.Option("Craft", self.craft,
                            enabled=g.crafting_unlocked(),
                            desc="Make things from materials.",
                            details="Materials in, tools and gear out. "
                                    "Each recipe has its own time."
                            if g.crafting_unlocked() else "Not yet."),
                 tui.Option("Rest", self.rest,
                            desc="Sleep a few hours, recover.",
                            details="Takes 3 to 5 hours. Both of you "
                                    "recover 5% of every bar per hour "
                                    "(2% when just going about)."
                                    + ("\n" + "\n".join(repellent_lines(g))
                                       if repellent_lines(g) else "")),
                 tui.Option("Pine", lambda: pine_menu(self),
                            desc="Ask Pine for something.",
                            details="Repellents for the night or the road,\n"
                                    "oils for Clest's weapon, extra bags."
                            + ("\n" + oil_line(g) if oil_line(g) else "")),
                 tui.Option("Extend Fire", self.extend_fire,
                            enabled=not g.at_village(),
                            desc=f"Fire remaining: {g.camp_time()}",
                            details=f"Each wood adds {gm.CAMP_FUEL // 3600} hours. "
                                    f"You have {g.bag.count('Wood')} wood."),
                 tui.Option("Back", lambda: -1, desc="Leave the camp menu."),
             ]).run()
    return gm.REBUILD


_gm = {"module": None, "game": None, "screen": None}


def _rune_user(screen, rune):
    def run():
        gm = _gm["module"]
        lines = learn_rune_item(screen.game, rune)
        if lines:
            gm.tui.sfx("quest")
            gm.tui.report(screen.scr, lines, title="Rune")
            screen.game.save_now()
            screen.refresh()
            return -1
        gm.tui.notify(screen.scr, can_learn_rune(screen.game, rune) or "Can't use that now.")
        return None
    return run


# ================================================== 4. WEAKENING MONSTERS
# Enemy families, for oils and banes.
PLANTS = {"Grass Sprite", "Flower Sprite", "Bark Sprite", "Flower Overgrowth",
          "Old Bramblehide", "Spore Puff", "Reed Stalker"}
SHELLED = {"Rock Sprite", "Tidepool Snapper", "Saltwind Hermit", "Stone Warden",
           "Obsidian Crawler", "Magma Centipede"}

# Weapon oils: Pine works one into Clest's weapon at camp; it lasts
# OIL_FIGHTS battles. "bonus": extra damage vs that family; on each hit
# Clest lands, "chance" to inflict the status.
OIL_FIGHTS = 5
OILS = {
    "Muck Oil": ("Common", "Gland slime rubbed into the edge.\nFor 5 fights: Clest's "
                 "hits may Poison (30%).", {"poison": 0.3},
                 {"Muck Gland": 1, "Muddle Residue": 2}),
    "Ember Oil": ("Uncommon", "Resin and ember shard, smoking.\nFor 5 fights: +25% damage "
                  "to plants and sprites;\nhits may set them Burning (20%).",
                  {"family": "plants", "bonus": 1.25, "burn": 0.2},
                  {"Ember Shard": 1, "Amber Resin": 1}),
    "Salt Oil": ("Uncommon", "Brine oil that eats into shell.\nFor 5 fights: +25% damage "
                 "to shelled foes;\nhits may crack them (Exposed, 25%).",
                 {"family": "shelled", "bonus": 1.25, "expose": 0.25},
                 {"Sea Salt": 3, "Driftwood": 1}),
}
FAMILIES = {"plants": PLANTS, "shelled": SHELLED}

# Throwables Pine uses in battle (Command > Item): debuffs on the enemy.
THROWABLES = {
    "Bitter Dust": ("Common", "Sulfur and grit in the eyes and mouth.\n"
                    "The enemy deals 20% less damage for 3 turns.", {"blunt": 3},
                    {"Sulfur": 1, "Flint": 2}),
    "Glare Flask": ("Common", "Sea glass that throws a blinding flash.\n"
                    "The enemy's hit chance x0.7 for 3 turns.", {"dazzle": 3},
                    {"Sea Glass": 1, "Glowing Moss": 1}),
    "Sap Snare": ("Uncommon", "A sticky resin net full of thorns.\n"
                  "The enemy is Slowed (SPD -4) for 3 turns.", {"slow": 3},
                  {"Amber Resin": 2, "Bramble Thorn": 2}),
    "Ash Balm": ("Uncommon", "Cool ash and charcoal paste. Clears debuffs\n"
                 "(Burning too), heals 25 HP and adds Ward 10.",
                 {"cleanse": True, "heal": 25, "ward": 10},
                 {"Ember Ash": 2, "Charcoal Lump": 1}),
}

# Bane charms: carried in the bag, +15% damage to one family of enemies.
BANE_BONUS = 1.15
BANES = {
    "Bark Bane": ("Common", "A knot of bark chips bound in twine.\n+15% damage to Bark "
                  "Sprites and Old Bramblehide.", {"Bark Sprite", "Old Bramblehide"},
                  {"Bark Chip": 5, "Wood": 1}),
    "Toad Bane": ("Common", "Dried glands on a cord. +15% damage\nto Mire Toads and the "
                  "Mire Queen.", {"Mire Toad", "Mire Queen"}, {"Toad Gland": 4}),
    "Hawk Bane": ("Uncommon", "Hawk feathers, crossed and tied.\n+15% damage to Crag Hawks "
                  "and the Windworn Roc.", {"Crag Hawk", "Windworn Roc"}, {"Hawk Feather": 5}),
    "Skitter Bane": ("Uncommon", "A string of skitter claws.\n+15% damage to Sand "
                     "Skitters.", {"Sand Skitter"}, {"Skitter Claw": 5}),
    "Lurker Bane": ("Uncommon", "A strip of lurker hide, knotted.\n+15% damage to Thicket "
                    "Lurkers.", {"Thicket Lurker"}, {"Lurker Hide": 3}),
    "Quill Bane": ("Uncommon", "A fan of stalker quills.\n+15% damage to Reed Stalkers.",
                   {"Reed Stalker"}, {"Stalker Quill": 5}),
    "Shard Bane": ("Uncommon", "Obsidian shards wrapped in hide.\n+15% damage to Obsidian "
                   "Crawlers and Magma Centipedes.", {"Obsidian Crawler", "Magma Centipede"},
                   {"Obsidian Shard": 5, "Lurker Hide": 1}),
    "Cinder Bane": ("Uncommon", "Ember ash sealed in a glass bead.\n+15% damage to Ember "
                    "Sprites and the Cinder Matron.", {"Ember Sprite", "Cinder Matron"},
                    {"Ember Ash": 5, "Ember Glass": 1}),
}
CHARM_MINUTES = 30

# the enemy debuff the throwables add
BLUNTED = 0.8


def _status_modifiers(book, s):
    out = _rune_status_mods(book, s)
    if s.name == "Blunted":
        holder = s.holder.name
        out.append(("combat.damage",
                    lambda v, ctx: v * BLUNTED if ctx.get("attacker") == holder else v))
    return out + _orig["modifiers"](book, s)


def _enemy_status(b, name, turns, text, **data):
    s = b.statuses.add(name, b.enemy, turns, "own", **data)
    return text if s else f"{b.enemy.name} resists!"


def _install_weakening(game_module):
    from testcontent import items as I
    for name, (rarity, desc, effect, needs) in THROWABLES.items():
        I.BATTLE_EFFECTS[name] = (rarity, desc, effect)
        combat.BATTLE_ITEMS[name] = effect.get("heal", 0)
    tables = ((OILS, "Consumable", BREW_MINUTES), (THROWABLES, "Consumable", BREW_MINUTES),
              (BANES, "Tool", CHARM_MINUTES))
    for table, cls, minutes in tables:
        for name, (rarity, desc, _e, needs) in table.items():
            for m in _content_modules(game_module):
                m.ITEMS[name] = (cls, rarity, desc)
                if hasattr(m, "CRAFT_RECIPES"):
                    m.CRAFT_RECIPES[name] = {"needs": dict(needs), "rarity": rarity,
                                             "minutes": minutes}
    try:
        import tui
        tui.set_word_colors({n: tui.rarity_color(v[0])
                             for n, v in {**OILS, **THROWABLES, **BANES}.items()})
    except Exception:
        pass
    orig = I.apply_effect

    def apply_effect(b, item, e, target=None):
        out = orig(b, item, e, target)
        extra = []
        if b.enemy.alive:
            if e.get("blunt"):
                extra.append(_enemy_status(b, "Blunted", e["blunt"],
                                           f"{b.enemy.name} deals less damage!"))
            if e.get("dazzle"):
                extra.append(_enemy_status(b, "Dazzled", e["dazzle"],
                                           f"{b.enemy.name} is Dazzled!"))
            if e.get("slow"):
                extra.append(_enemy_status(b, "Slowed", e["slow"],
                                           f"{b.enemy.name} is Slowed!", spd=4))
        return "\n".join([x for x in [out] + extra if x])
    I.apply_effect = apply_effect


def apply_oil(game, name):
    if not game.bag.take(name):
        return None
    _fat(game)["oil"] = [name, OIL_FIGHTS]
    return f"Pine works {name} into the weapon. It lasts {OIL_FIGHTS} fights."


def oil_line(game):
    oil = _fat(game).get("oil")
    return f"{oil[0]}: {oil[1]} fights left" if oil and oil[1] > 0 else None


def _oil_mods(b):
    """This battle's oil effects (removed when it ends)."""
    oil = _fat(b.game).get("oil")
    if not oil or oil[1] <= 0 or oil[0] not in OILS:
        return
    e = OILS[oil[0]][2]
    family = FAMILIES.get(e.get("family"), ())
    me = b.clest.name
    src = "fatten:oil"

    def struck(ctx):
        """The enemy Clest hit, or None (every enemy in a pack is oiled)."""
        if ctx.get("attacker") != me:
            return None
        return next((f for f in getattr(b, "enemies", None) or [b.enemy]
                     if f.name == ctx.get("defender")), None)

    if e.get("bonus"):
        b.game.mods.add("combat.damage", source=src, fn=lambda v, ctx: v * e["bonus"]
                        if struck(ctx) is not None and ctx.get("defender") in family else v)

    def on_hit(v, ctx):
        f = struck(ctx)
        if v <= 0 or f is None or ctx.get("kind") not in ("attack", "skill") or not f.alive:
            return v
        foe = f.name
        if e.get("poison") and b.rng.random() < e["poison"]:
            E.inflict(b, "Poisoned", f, 3, "round", text=f"{foe}\nis Poisoned!", dmg=3)
        if e.get("burn") and foe in family and b.rng.random() < e["burn"]:
            E.inflict(b, "Burning", f, 3, "round", text=f"{foe}\nis Burning!", dmg=3)
        if e.get("expose") and foe in family and b.rng.random() < e["expose"]:
            if b.statuses.add("Exposed", f, 2):
                b.say(f"{foe}'s shell\ncracks! Exposed!", "alert", combat.OURS)
        return v
    b.game.mods.add("combat.hp_loss", source=src, fn=on_hit)
    b._fat_oiled = True


def _bane_mods(game):
    mods = game.mods
    if getattr(mods, "_fat_bane", False):
        return
    mods._fat_bane = True

    def bane(v, ctx):
        if ctx.get("attacker") != game.clest.name:
            return v
        foe = ctx.get("defender")
        for name, (_r, _d, family, _n) in BANES.items():
            if foe in family and game.bag.count(name):
                return v * BANE_BONUS
        return v
    mods.add("combat.damage", fn=bane, source="fatten:bane")


def battle_init(self, *a, **kw):
    if a:
        _strip_pine_hp(a[0])            # Battle(game, enemy, ...)
    _orig["battle_init"](self, *a, **kw)
    _bane_mods(self.game)
    _passive_mods(self.game)
    self.game.mods._fat_battle = self
    _oil_mods(self)
    _passive_battle_start(self)


def battle_finish(self):
    _passive_battle_end(self)
    _orig["battle_finish"](self)
    self.game.mods.remove_source("fatten:oil")
    if getattr(self, "_fat_oiled", False):
        oil = _fat(self.game).get("oil")
        if oil:
            oil[1] -= 1
            if oil[1] <= 0:
                _fat(self.game).pop("oil", None)
        self._fat_oiled = False


def _pine_oils(screen):
    gm = _gm["module"]
    tui = gm.tui
    g = screen.game

    def oiler(name):
        def run():
            line = apply_oil(g, name)
            if line:
                tui.sfx("heal")
                tui.report(screen.scr, [line], title="Pine")
                g.save_now()
                screen.refresh()
            return -1
        return run

    def oils():
        opts = [tui.Option(f"{n} x{g.bag.count(n)}", oiler(n), desc=OILS[n][1].split("\n")[0],
                           details=OILS[n][1].split("\n", 1)[-1])
                for n in OILS if g.bag.count(n)]
        if not opts:
            opts = [tui.Option("(none)", lambda: -1, desc="No oils in the bag.",
                               details="Craft them once you know the recipe.")]
        opts.append(tui.Option("Back", lambda: -1, desc="Never mind."))
        tui.Menu(screen.scr, 8, 9, 20, len(opts) + 2, opts, title="Oils",
                 border_color="yellow", layout=screen.popup_layout(8, 9, 20, len(opts) + 2),
                 desc_panel=screen.info).run()
        return gm.REBUILD
    return tui.Option("Oils", oils, desc="Pine oils Clest's weapon.",
                      details=oil_line(g) or "No oil on the weapon. A new one replaces the old.")


PINE_MENU_EXTRA.append(_pine_oils)


# ============================== 5. RECIPES, ARMOR, BAGS, MONEY, DEFEAT
# Practiced: from the 5th time you make a consumable or food, each one
# you make comes out as 2.
PRACTICED_AT = 5
PRACTICED_KINDS = ("Consumable", "Food")

# Crafted goods sell clearly above their ingredients.
CRAFT_SELL_MUL, CRAFT_SELL_ADD = 1.6, 1

# Bags: Pine carries up to MAX_BAGS extra bags (Camp > Pine > Bags).
MAX_BAGS = 3
BAGS = {
    "Woven Satchel": ("Common", "Grass woven tight into a shoulder bag.\n"
                      "Pine carries it: +4 bag slots.", 4,
                      {"Grass Essence": 6, "Wood": 2}),
    "Reed Pack": ("Uncommon", "A stiff pack of plaited reed on an ironbark frame.\n"
                  "Pine carries it: +8 bag slots.", 8, {"Reed Fiber": 6, "Ironbark": 2}),
    "Hide Pack": ("Uncommon", "Lurker hide, stitched with reed.\n"
                  "Pine carries it: +12 bag slots.", 12, {"Lurker Hide": 4, "Reed Fiber": 4}),
    "Dewsilk Pack": ("Rare", "Dewsilk over a frame of hawk quills. Light as air.\n"
                     "Pine carries it: +16 bag slots.", 16,
                     {"Dewsilk": 6, "Hawk Feather": 4, "Lurker Hide": 2}),
}
BAG_MINUTES = 45

# Armor recipes: name -> (rarity, kind, slot, DEF, RES, SPD, EVA, desc, needs)
ARMOR_RECIPES = {
    "Bark Vest": ("Uncommon", "Leather", "Chestplate", 1.0, 1, 0, 2,
                  "Bark chips sewn over ironbark strips. Light and tough.",
                  {"Bark Chip": 6, "Ironbark": 2}),
    "Lurker Hide Coat": ("Uncommon", "Leather", "Chestplate", 1.4, 2, 0, 4,
                         "A thicket cat's hide. Quiet, and hard to pin down.",
                         {"Lurker Hide": 4, "Bramble Thorn": 2}),
    "Hawk Feather Boots": ("Uncommon", "Leather", "Boots", 0.5, 0, 0.3, 6,
                           "Feathered boots. Quick steps.",
                           {"Hawk Feather": 4, "Lurker Hide": 1}),
    "Warden Helm": ("Uncommon", "Metal", "Headgear", 1.4, 2, -0.2, 0,
                    "A Stone Warden's shell, hammered to fit a head.",
                    {"Warden Stone": 2, "Raw Iron Ore": 2}),
    "Shell Greaves": ("Uncommon", "Metal", "Leg Plates", 1.6, 3, -0.2, 0,
                      "Snapper shell plates over driftwood. Salt-proof.",
                      {"Snapper Shell": 3, "Driftwood": 2}),
    "Drake Scale Mail": ("Rare", "Metal", "Chestplate", 3.0, 6, -0.5, 0,
                         "Overlapping drake scales. Fire slides off it.",
                         {"Drake Scale": 3, "Raw Iron Ore": 4}),
}
ARMOR_MINUTES = 60

# Defeat costs money: this share of the copper Clest carries.
DEFEAT_COPPER = 0.25


def acquire(self, name, amount=1, source="dropped"):
    if source in ("crafted", "cooked") and amount > 0 and \
            _gm["module"].ITEMS.get(name, ("",))[0] in PRACTICED_KINDS:
        counts = self.crafted if source == "crafted" else self.cooked
        after = counts.get(name, 0) + (0 if source == "crafted" else amount)
        before = after - amount
        amount += max(0, after - max(before, PRACTICED_AT - 1))
    return _orig["acquire"](self, name, amount, source)


def _install_gear(game_module):
    import armor
    import city
    for name, (rarity, desc, size, needs) in BAGS.items():
        for m in _content_modules(game_module):
            m.ITEMS[name] = ("Bag", rarity, desc)
            if hasattr(m, "CRAFT_RECIPES"):
                m.CRAFT_RECIPES[name] = {"needs": dict(needs), "rarity": rarity,
                                         "minutes": BAG_MINUTES}
    for name, (rarity, kind, slot, df, res, spd, eva, desc, needs) in ARMOR_RECIPES.items():
        price = round(60 * (df + res / 2 + eva / 4 + 1))
        armor.ARMOR[name] = armor.Armor(kind, slot, df, res, spd, eva, price, desc)
        for m in _content_modules(game_module):
            m.ITEMS[name] = (kind, rarity, desc)
            if hasattr(m, "EQUIP"):
                m.EQUIP[name] = slot
            if hasattr(m, "CRAFT_RECIPES"):
                m.CRAFT_RECIPES[name] = {"needs": dict(needs), "rarity": rarity,
                                         "minutes": ARMOR_MINUTES}
    # sell prices for everything this plan lets you craft
    items = game_module.ITEMS if game_module else {}

    def worth(name, seen=()):
        if name in city.SELL_ITEM:
            return city.SELL_ITEM[name]
        cls, rarity, _d = items.get(name, ("", "Trash", ""))
        return city.SELL.get(rarity.lower(), 0) * city.SELL_CLASS.get(cls, 1)
    crafted = {**{n: v[3] for n, v in BREWS.items()}, **{n: v[3] for n, v in CAMP_GEAR.items()},
               **{n: v[3] for n, v in REPELLENTS.items()}, **{n: v[3] for n, v in OILS.items()},
               **{n: v[3] for n, v in THROWABLES.items()}, **{n: v[3] for n, v in BANES.items()},
               **{n: v[3] for n, v in BAGS.items()}, **{n: v[-1] for n, v in ARMOR_RECIPES.items()}}
    for name, needs in crafted.items():
        base = sum(worth(i) * k for i, k in needs.items())
        city.SELL_ITEM[name] = max(2, round(base * CRAFT_SELL_MUL + CRAFT_SELL_ADD))
    try:
        import tui
        tui.set_word_colors({n: tui.rarity_color(v[0])
                             for n, v in {**BAGS, **ARMOR_RECIPES}.items()})
    except Exception:
        pass


def bags_on(game):
    return _fat(game).setdefault("bags", [])


def equip_bag(game, name):
    """Pine takes a bag from the bag and carries it. Returns a line or None."""
    worn = bags_on(game)
    if name not in BAGS or len(worn) >= MAX_BAGS or not game.bag.take(name):
        return None
    worn.append(name)
    game.bag.capacity += BAGS[name][2]
    return f"Pine carries the {name}: +{BAGS[name][2]} slots ({game.bag.capacity} now)."


def unequip_bag(game, name):
    worn = bags_on(game)
    if name not in worn:
        return None
    size = BAGS[name][2]
    if game.bag.used_slots + 1 > game.bag.capacity - size:
        return "Not enough room: empty some slots first."
    worn.remove(name)
    game.bag.capacity -= size
    game.bag.add(name)
    return f"Pine puts the {name} back in the bag ({game.bag.capacity} slots now)."


def _pine_bags(screen):
    gm = _gm["module"]
    tui = gm.tui
    g = screen.game

    def act(fn, name):
        def run():
            line = fn(g, name)
            if line:
                tui.report(screen.scr, [line], title="Pine")
                g.save_now()
                screen.refresh()
            return -1
        return run

    def bags():
        worn = bags_on(g)
        opts = [tui.Option(f"Carry {n}", act(equip_bag, n), enabled=len(worn) < MAX_BAGS,
                           desc=BAGS[n][1].split("\n")[0], details=f"+{BAGS[n][2]} slots")
                for n in BAGS if g.bag.count(n)]
        opts += [tui.Option(f"Take off {n}", act(unequip_bag, n),
                            desc=f"Put the {n} back in the bag.",
                            details=f"-{BAGS[n][2]} slots") for n in worn]
        if not opts:
            opts = [tui.Option("(none)", lambda: -1, desc="No bags to carry.",
                               details="Bags can be crafted.")]
        opts.append(tui.Option("Back", lambda: -1, desc="Never mind."))
        tui.Menu(screen.scr, 8, 9, 22, len(opts) + 2, opts, title="Bags",
                 border_color="green", layout=screen.popup_layout(8, 9, 22, len(opts) + 2),
                 desc_panel=screen.info).run()
        return gm.REBUILD
    worn = bags_on(g)
    return tui.Option("Bags", bags, desc="Pine carries extra bags.",
                      details=(f"Carrying {len(worn)}/{MAX_BAGS}: " + ", ".join(worn))
                      if worn else f"Pine can carry up to {MAX_BAGS} extra bags.")


PINE_MENU_EXTRA.append(_pine_bags)


def recover_defeat(self):
    _gm["game"] = self
    lost = int(self.copper * DEFEAT_COPPER)
    self.copper -= lost
    _fat(self)["defeat_cost"] = lost
    return _orig["recover_defeat"](self)


def battle_lines(enemy, outcome, drops, *a, **kw):
    """GameScreen.battle_lines is a staticmethod: the game comes from _gm."""
    title, color, lines = _orig["battle_lines"](enemy, outcome, drops, *a, **kw)
    game = _gm.get("game")
    if outcome == "lose" and game is not None:
        lost = _fat(game).pop("defeat_cost", 0)
        if lost:
            lines = list(lines) + [f"Lost {lost} copper."]
    return title, color, lines


# ============================================================ 6. RUNES
# Every area's materials fuse (Lotus > Rune Crucible) into 2 runes for
# Clest's skills and 1 for a Pine spell. Runes are ITEMS (owner: so they
# can also be quest rewards and rare drops): use one from the bag to learn
# it (no skill points); using another copy ranks it up to II and III.
# Until a rune has been learned once its effect shows ???; its name,
# ingredients and weapon types always show.
MAX_RANK = 3
RANK_POWER = 0.2             # +20% power (and healing) per rank above I
HEAVY3 = ("Greatsword", "Axe", "Hammer")


def _rank(game, key):
    return _fat(game).setdefault("runes", {}).get(key, 0)


def _m(b, key):
    return 1 + RANK_POWER * (max(1, _rank(b.game, key)) - 1)


def _bs():
    import battle_skills
    return battle_skills


def _a(b):
    return b.clest.effective_attrs()


# ---- Clest's rune skill handlers (b, skill, label)
def _petal_feint(b, s, l):
    landed, _, _ = _bs()._hit(b, s, l)
    b.statuses.add("Riposte", b.clest, 2, "enemy", eva=_a(b)["DEX"])
    _bs()._say(b, "Clest slips aside. EVA up!", "defend")


def _stone_skin(b, s, l):
    b.statuses.add("Guarded", b.clest, 2, "enemy", cut=min(0.6, 0.30 * _m(b, s.key)))
    _bs()._say(b, f"{l}\nStone Skin: {round(30 * _m(b, s.key))}% less damage.", "defend")


def _heartwood(b, s, l):
    hard = b.statuses.has(b.enemy, "Hardened")
    landed, _, _ = _bs()._hit(b, s, l, pierce=hard)
    if landed and hard:
        b.statuses.remove(b.statuses.get(b.enemy, "Hardened"))
        _bs()._say(b, f"{b.enemy.name}'s guard\nsplinters!", "alert")


def _barkhide(b, s, l):
    df = round(_a(b)["VIT"] * 0.3 * _m(b, s.key), 1)
    b.statuses.add("Barkhide", b.clest, 3, "own", df=df)
    _bs()._say(b, f"{l}\nDEF +{df:g} for 3 turns.", "defend")


def _venom_jab(b, s, l):
    landed, _, _ = _bs()._hit(b, s, l)
    if landed and b.enemy.alive:
        E.inflict(b, "Poisoned", b.enemy, 3, "round", text=f"{b.enemy.name}\nis Poisoned!",
                  dmg=round((3 + _a(b)["DEX"] // 5) * _m(b, s.key)))


def _leech(b, s, l):
    landed, _, dmg = _bs()._hit(b, s, l)
    if landed and dmg:
        got = b.heal(b.clest, max(1, weapons.floor(dmg * 0.5 * _m(b, s.key))), s.name)
        if got:
            _bs()._say(b, f"Clest +{got} HP", "heal")


def _spark(b, s, l):
    landed, _, _ = _bs()._hit(b, s, l)
    if landed and b.enemy.alive:
        E.inflict(b, "Burning", b.enemy, 3, "round", text=f"{b.enemy.name}\nis Burning!",
                  dmg=round((3 + _a(b)["TEN"] // 5) * _m(b, s.key)))


def _brace(b, s, l):
    cap = max(0.1, 0.20 / _m(b, s.key))
    b.statuses.add("Braced", b.clest, 2, "enemy", cap=cap)
    _bs()._say(b, f"{l}\nThe next hit takes at most {round(cap * 100)}% of her HP.", "defend")


def _hunters_mark(b, s, l):
    mul = 1 + 0.2 * _m(b, s.key)
    b.statuses.add("Marked", b.enemy, 3, "own", mul=mul)
    _bs()._say(b, f"{l}\n{b.enemy.name} takes {round((mul - 1) * 100)}% more\nfrom Clest.", "alert")


def _thorn_coat(b, s, l):
    b.statuses.add("Thorn Coat", b.clest, 3, "enemy", frac=0.3 * _m(b, s.key))
    _bs()._say(b, f"{l}\nThorns cover Clest.", "defend")


def _shell_crack(b, s, l):
    landed, _, _ = _bs()._hit(b, s, l, pierce=True)
    if landed and b.enemy.alive and b.statuses.add("Exposed", b.enemy, 3):
        _bs()._say(b, f"{b.enemy.name}\nis Exposed!", "alert")


def _riptide(b, s, l):
    landed, _, _ = _bs()._hit(b, s, l)
    if landed and b.enemy.alive and b.statuses.add("Slowed", b.enemy, 2, "own", spd=4):
        _bs()._say(b, f"{b.enemy.name}\nis swept off its feet. Slowed!", "alert")


def _mire_grip(b, s, l):
    landed, _, _ = _bs()._hit(b, s, l)
    if landed and b.enemy.alive and b.statuses.add("Gripped", b.enemy, 2, "own"):
        _bs()._say(b, f"{b.enemy.name}\nis held fast: no skills!", "alert")


def _second_breath(b, s, l):
    c = b.clest
    sp = round((_a(b)["TEN"] * 2 + 10) * _m(b, s.key))
    before = c.now("SP")
    c.change("SP", sp)
    _bs()._say(b, f"{l}\nClest +{c.now('SP') - before} SP", "heal")


def _flame_edge(b, s, l):
    add = round((_a(b)["TEN"] * 0.5 + 3) * _m(b, s.key))
    b.statuses.add("Flame Edge", b.clest, 3, "own", add=add)
    _bs()._say(b, f"{l}\nThe weapon burns: +{add} damage a hit.", "alert")


def _cinder_guard(b, s, l):
    for name in ("Burning", "Poisoned"):
        st = b.statuses.get(b.clest, name)
        if st:
            b.statuses.remove(st)
    b.statuses.add("Cinder Guard", b.clest, 4, "enemy", res=round(25 * _m(b, s.key)))
    _bs()._say(b, f"{l}\nNo burning; RES up.", "defend")


def _briar_rush(b, s, l):
    for _ in range(3):
        if not b.enemy.alive:
            break
        landed, _, _ = _bs()._hit(b, s, l)
        if landed and b.enemy.alive and b.rng.random() < 0.4:
            b.statuses.add("Bleeding", b.enemy, 3, "round")


def _hawk_eye(b, s, l):
    b.statuses.add("Hawk Eye", b.clest, 2, "own", crit=0.25 * _m(b, s.key))
    _bs()._say(b, f"{l}\nACC and crit chance up.", "alert")


def _magma_breaker(b, s, l):
    c = b.clest
    cost = min(c.now("HP") - 1, max(1, weapons.floor(c.now("HP") * 0.15)))
    c.change("HP", -cost)
    b.changed(c, -cost)
    _bs()._hit(b, s, f"{l} (-{cost} HP)")


def _scale_ward(b, s, l):
    df = round(_a(b)["VIT"] * 0.5 * _m(b, s.key), 1)
    b.statuses.add("Scale Ward", b.clest, 6, "enemy", df=df)
    _bs()._say(b, f"{l}\nDEF +{df:g}, RES +10.", "defend")


def _gale_step(b, s, l):
    b.statuses.add("Evasive", b.clest, 2, "enemy", mul=2.0)
    b.extra = b.clest
    _bs()._say(b, f"{l}\nClest rides the wind: EVA up, and again!", "alert")


# ---- hits on more than one enemy (owner: "do all of those", 2026-12-19;
# fights have up to 3 enemies now). DRAFT numbers.
SWEEP_SHARE = 0.6          # Sweeping Blow: the others take this much
PIERCE_SHARE = 0.5         # Piercing Thrust: the one behind the target
# existing skills that now spill onto the other enemies: key -> share
AREA_SPLASH = {"whirlwind": 0.5, "cataclysm": 0.4, "r_magma_breaker": 0.35}


def _others(b):
    t = b.enemy
    return [e for e in getattr(b, "enemies", None) or [t] if e is not t and e.alive]


def _splash_on(b, skill, label, targets, share):
    """The skill's power x share on each of these enemies (each rolls to
    hit). Returns the total damage."""
    from testcontent import squads
    bs = _bs()
    total = 0
    for e in targets:
        with squads.focus(b, e):
            if not b.hits(b.clest, e):
                b.say(f"{label}\nmisses {e.name}!", "miss", "red")
                continue
            b.impact(e)
            dmg = b.damage(b.clest, e, bs.power(b, skill) * share, kind="skill")
            total += dmg
            b.say(f"{label}\n{e.name} -{dmg} HP", "attack", "green")
    return total


def _sweep(b, s, l):
    landed, _, _ = _bs()._hit(b, s, l)
    if landed:
        _splash_on(b, s, l, _others(b), SWEEP_SHARE * _m(b, s.key))


def _pierce(b, s, l):
    landed, _, _ = _bs()._hit(b, s, l)
    if landed:
        behind = _others(b)[:1]
        _splash_on(b, s, l, behind, PIERCE_SHARE * _m(b, s.key))


def _skill_use_area(orig):
    """Existing skills in AREA_SPLASH spill onto the other enemies when
    they land on the target."""
    def use(b, key):
        target = b.enemy
        before = target.now("HP") if target is not None else 0
        out = orig(b, key)
        share = AREA_SPLASH.get(key)
        if share and target is not None and target.now("HP") < before:
            import active_skills
            with_target = [e for e in getattr(b, "enemies", None) or [] if e is not target and e.alive]
            if with_target:
                from testcontent import squads
                with squads.focus(b, target):
                    _splash_on(b, active_skills.SKILLS[key], f"[{active_skills.SKILLS[key].name}]",
                               with_target, share)
        return out
    return use


# key: (name, area, weapons (None = any), attribute, SP, cooldown, power fn
#       or None, crit bonus, handler, effect text, recipe)
BLADES = ("Sword", "Dagger", "Dual Blades")
MELEE = ("Sword", "Dagger", "Dual Blades", "Greatsword", "Axe", "Hammer", "Spear", "Staff")
RUNE_SKILLS = {
    "r_petal_feint": ("Petal Feint", "Lush Expanse", BLADES, "DEX", 6, 2,
                      lambda a, w, c: a["DEX"] * 1.5 + w + 3, 0, _petal_feint,
                      "Deals DEX x 1.5 + WAM + 3, then EVA + DEX for 2 enemy turns.",
                      {"Flower Essence": 4, "Grass Sprite Bulb": 2}),
    "r_stone_skin": ("Stone Skin", "Lush Expanse", None, "VIT", 5, 3, None, 0, _stone_skin,
                     "Takes 30% less damage for 2 enemy turns.",
                     {"Rock Essence": 5, "Wood": 2}),
    "r_heartwood": ("Heartwood Swing", "Looming Forest", HEAVY3, "BRU", 8, 2,
                    lambda a, w, c: a["BRU"] * 2.2 + w + 6, 0, _heartwood,
                    "Deals BRU x 2.2 + WAM + 6. Against a Hardened enemy it ignores DEF "
                    "and breaks the hardening.", {"Heartwood": 2, "Ironbark": 3}),
    "r_barkhide": ("Barkhide", "Looming Forest", None, "VIT", 6, 4, None, 0, _barkhide,
                   "DEF + VIT x 0.3 for 3 turns.", {"Bark Chip": 5, "Amber Resin": 1}),
    "r_venom_jab": ("Venom Jab", "Mucky Swamp", ("Dagger", "Spear", "Bow"), "DEX", 7, 2,
                    lambda a, w, c: a["DEX"] * 1.4 + w, 0, _venom_jab,
                    "Deals DEX x 1.4 + WAM and Poisons (3 + DEX/5 a round, 3 rounds).",
                    {"Muck Gland": 2, "Stalker Quill": 2}),
    "r_leech": ("Leech Strike", "Mucky Swamp", MELEE, "BRU", 8, 3,
                lambda a, w, c: a["BRU"] * 1.8 + w, 0, _leech,
                "Deals BRU x 1.8 + WAM; Clest heals half the damage dealt.",
                {"Toad Gland": 3, "Swamp Lily": 1}),
    "r_spark": ("Spark Strike", "Charred Hillside", ("Staff", "Sword"), "TEN", 8, 2,
                lambda a, w, c: a["TEN"] * 1.8 + w + 4, 0, _spark,
                "Deals TEN x 1.8 + WAM + 4 and sets the enemy Burning (3 + TEN/5 a round).",
                {"Ember Shard": 3, "Sulfur": 2}),
    "r_brace": ("Brace", "Charred Hillside", None, "VIT", 6, 4, None, 0, _brace,
                "The next enemy hit (within 2 enemy turns) takes at most 20% of Clest's HP.",
                {"Warden Stone": 1, "Flint": 3}),
    "r_hunters_mark": ("Hunter's Mark", "Hollowroot Weald", ("Bow", "Spear"), "DEX", 6, 4,
                       None, 0, _hunters_mark,
                       "The enemy takes 20% more damage from Clest for 3 of its turns.",
                       {"Bramble Thorn": 3, "Lurker Hide": 1}),
    "r_thorn_coat": ("Thorn Coat", "Hollowroot Weald", None, "VIT", 6, 4, None, 0, _thorn_coat,
                     "For 3 enemy turns, 30% of each hit Clest takes goes back to the enemy.",
                     {"Bramble Thorn": 5, "Cap Mushroom": 1}),
    "r_shell_crack": ("Shell Crack", "Saltwind Coast", HEAVY3, "BRU", 9, 3,
                      lambda a, w, c: a["BRU"] * 2.0 + w + 5, 0, _shell_crack,
                      "Deals BRU x 2 + WAM + 5 ignoring DEF; the enemy is Exposed for 3 turns.",
                      {"Skitter Claw": 3, "Sea Salt": 2}),
    "r_riptide": ("Riptide", "Saltwind Coast", ("Spear", "Staff"), "DEX", 7, 3,
                  lambda a, w, c: a["DEX"] * 1.5 + w, 0, _riptide,
                  "Deals DEX x 1.5 + WAM; the enemy is Slowed (SPD -4) for 2 turns.",
                  {"Driftwood": 3, "Sea Glass": 1}),
    "r_mire_grip": ("Mire Grip", "Sunken Fen", HEAVY3 + ("Spear",), "BRU", 8, 4,
                    lambda a, w, c: a["BRU"] * 1.6 + w, 0, _mire_grip,
                    "Deals BRU x 1.6 + WAM; the enemy can't use its skills for 2 turns.",
                    {"Peat": 3, "Reed Fiber": 2}),
    "r_second_breath": ("Second Breath", "Sunken Fen", None, "TEN", 0, 5, None, 0,
                        _second_breath, "Restores TEN x 2 + 10 SP.",
                        {"Reed Fiber": 3, "Swamp Lily": 2}),
    "r_flame_edge": ("Flame Edge", "Ember Ridge", BLADES + ("Axe",), "TEN", 7, 5, None, 0,
                     _flame_edge, "For 3 turns Clest's hits deal + TEN x 0.5 + 3.",
                     {"Ember Shard": 3, "Obsidian Shard": 2}),
    "r_cinder_guard": ("Cinder Guard", "Ember Ridge", None, "VIT", 6, 5, None, 0, _cinder_guard,
                       "Puts out Burning and Poison; can't be set Burning and RES +25 "
                       "for 4 enemy turns.", {"Obsidian Shard": 3, "Charcoal Lump": 2}),
    "r_briar_rush": ("Briar Rush", "Briar Pass", ("Dual Blades", "Dagger"), "DEX", 10, 3,
                     lambda a, w, c: a["DEX"] * 0.7 + w, 0, _briar_rush,
                     "3 hits of DEX x 0.7 + WAM; each may cause Bleeding (40%).",
                     {"Bramble Thorn": 4, "Hawk Feather": 2}),
    "r_hawk_eye": ("Hawk Eye", "Briar Pass", ("Bow", "Spear", "Dagger"), "DEX", 6, 4, None, 0,
                   _hawk_eye, "Hit chance x1.5 and crit chance +25% for 2 turns.",
                   {"Hawk Feather": 4, "Heather Sprig": 1}),
    "r_magma_breaker": ("Magma Breaker", "Cinder Caldera", HEAVY3, "BRU", 12, 4,
                        lambda a, w, c: a["BRU"] * 3.5 + w + 12, 0, _magma_breaker,
                        "Costs 15% of current HP. Deals BRU x 3.5 + WAM + 12.",
                        {"Slag Lump": 3, "Ember Glass": 1}),
    "r_scale_ward": ("Scale Ward", "Cinder Caldera", None, "VIT", 8, 6, None, 0, _scale_ward,
                     "DEF + VIT x 0.5 and RES +10 for 6 enemy turns.",
                     {"Obsidian Shard": 3, "Slag Lump": 2}),
    "r_skyfall": ("Skyfall", "Windworn Highlands", ("Greatsword", "Spear", "Bow"), "BRU/DEX",
                  14, 5, lambda a, w, c: max(a["BRU"], a["DEX"]) * 3 + w + 10, 20,
                  lambda b, s, l: _bs()._hit(b, s, l),
                  "Deals (the higher of BRU and DEX) x 3 + WAM + 10, +20% crit chance.",
                  {"Raw Iron Ore": 4, "Hawk Feather": 3}),
    "r_gale_step": ("Gale Step", "Windworn Highlands", BLADES + ("Bow",), "DEX", 8, 5, None, 0,
                    _gale_step, "EVA x2 for 2 enemy turns, and Clest acts again at once.",
                    {"Dewsilk": 2, "Hawk Feather": 3}),
    # hits on more than one enemy (DRAFT)
    "r_sweep": ("Sweeping Blow", "Looming Forest", HEAVY3, "BRU", 7, 2,
                lambda a, w, c: a["BRU"] * 1.6 + w + 4, 0, _sweep,
                "Hits every enemy: BRU x 1.6 + WAM + 4 on the target, 60% of that on "
                "each of the others.",
                {"Wood": 4, "Bark Chip": 3, "Thistle Down": 1}),
    "r_pierce": ("Piercing Thrust", "Mucky Swamp", ("Spear", "Bow"), "DEX", 6, 1,
                 lambda a, w, c: a["DEX"] * 1.8 + w + 4, 10, _pierce,
                 "DEX x 1.8 + WAM + 4 through the target, then half of that into the "
                 "enemy behind it.",
                 {"Reed Fiber": 3, "Muck Gland": 2}),
}


# ---- Pine's rune spells: handler(b, rank multiplier) -> log text
def _mend(b, m):
    got = b.heal(b.clest, round((12 + 3 * b.game.pine.level) * m), "Mend")
    return f"Clest +{got} HP"


def _soothe(b, m):
    gone = b.statuses.cleanse(b.clest)
    got = b.heal(b.clest, round(5 * m), "Soothe")
    return ("Cleansed " + ", ".join(gone) if gone else "Nothing to cleanse") + f"\nClest +{got} HP"


def _sap(b, m):
    s = b.statuses.add("Blunted", b.enemy, 3, "own")
    return f"{b.enemy.name} deals less damage!" if s else f"{b.enemy.name} resists!"


def _snare(b, m):
    s = b.statuses.add("Slowed", b.enemy, 3, "own", spd=round(4 * m))
    return f"{b.enemy.name} is Slowed!" if s else f"{b.enemy.name} resists!"


def _tidecall(b, m):
    frac = b.clest.now("HP") / max(1, b.clest.most("HP"))
    n = 3 if frac < 0.25 else 2 if frac < 0.5 else 1
    n = round(n * m)
    b.regen += n
    return f"Clest Regen x{b.regen}"


def _drain(b, m):
    dmg = b.damage(b.pine, b.enemy, round((8 + 2 * b.game.pine.level) * m), kind="spell")
    before = b.pine.now("MP")
    b.pine.change("MP", 8)
    return f"{b.enemy.name} -{dmg} HP\nPine +{b.pine.now('MP') - before} MP"


def _kindle(b, m):
    b.statuses.add("Kindled", b.clest, 3, "own", mul=1 + 0.15 * m)
    return f"Clest hits {round(15 * m)}% harder"


def _haste(b, m):
    b.statuses.add("Hasted", b.clest, 3, "own", spd=round(4 * m))
    return "Clest SPD up!"


def _renew(b, m):
    b.statuses.add("Unbroken", b.clest, 3, "own")
    return "Clest won't fall to the next blow"


def _sanctuary(b, m):
    b.statuses.add("Sanctuary", b.clest, 1, "enemy", who=(b.clest.name, b.pine.name))
    return "A light shelters them both"


# name: (area, MP, handler, effect text, recipe)
def _thornburst(b, m):
    """Pine: thorns burst under every enemy."""
    from testcontent import squads
    lines = []
    base = round((6 + 2 * b.game.pine.level) * m)
    for e in [e for e in getattr(b, "enemies", None) or [b.enemy] if e.alive]:
        with squads.focus(b, e):
            b.impact(e)
            dmg = b.damage(b.pine, e, base, kind="spell")
        lines.append(f"{e.name} -{dmg} HP")
    return "\n".join(lines) or "Nothing to hit."


RUNE_SPELLS = {
    "Thornburst": ("Charred Hillside", 12, _thornburst,
                   "Thorns burst under every enemy: 6 + 2 per Pine level to each.",
                   {"Ember Ash": 3, "Bramble Thorn": 2, "Charcoal Lump": 1}),
    "Mend": ("Looming Forest", 6, _mend, "Heals Clest 12 + 3 per Pine level.",
             {"Glowing Moss": 3, "Wisp Light": 1, "Heartwood": 1}),
    "Soothe": ("Mucky Swamp", 5, _soothe, "Clears Clest's debuffs and heals 5.",
               {"Swamp Lily": 3, "Pond Pearl": 1}),
    "Sap": ("Charred Hillside", 7, _sap, "The enemy deals 20% less damage for 3 turns.",
            {"Ember Ash": 3, "Hawk Feather": 2, "Charcoal Lump": 1}),
    "Snare": ("Hollowroot Weald", 6, _snare, "The enemy is Slowed (SPD -4) for 3 turns.",
              {"Spore Dust": 4, "Puffcap Spores": 2}),
    "Tidecall": ("Saltwind Coast", 6, _tidecall,
                 "Adds Regen: 1 stack, 2 below half HP, 3 below a quarter.",
                 {"Sea Glass": 2, "Sea Salt": 3, "Glowing Moss": 1}),
    "Drain": ("Sunken Fen", 0, _drain, "Hits the enemy for 8 + 2 per Pine level; Pine +8 MP.",
              {"Toad Gland": 2, "Peat": 2, "Pond Pearl": 1}),
    "Kindle": ("Ember Ridge", 8, _kindle, "Clest deals 15% more damage for 3 turns.",
               {"Ember Ash": 4, "Ember Glass": 1}),
    "Haste": ("Briar Pass", 8, _haste, "Clest SPD +4 for 3 turns.",
              {"Heather Sprig": 3, "Hawk Feather": 2, "Rock Essence": 1}),
    "Renew": ("Cinder Caldera", 12, _renew, "Clest survives the next lethal hit at 1 HP.",
              {"Imp Horn": 2, "Ember Glass": 1}),
    "Sanctuary": ("Windworn Highlands", 20, _sanctuary,
                  "Neither of them takes damage for one enemy turn.",
                  {"Rune Shard": 1, "Dewsilk": 2, "Rock Essence": 3}),
}

# Rare drops (owner: runes can drop). enemy -> {rune key: chance}. Each
# miniboss always drops its rune.
RUNE_DROPS = {
    "Flower Sprite": {"r_petal_feint": 0.02}, "Rock Sprite": {"r_stone_skin": 0.02},
    "Bark Sprite": {"r_barkhide": 0.02}, "Glade Wisp": {"Mend": 0.01},
    "Mire Toad": {"r_leech": 0.02, "r_mire_grip": 0.01, "r_second_breath": 0.01},
    "Reed Stalker": {"r_venom_jab": 0.02}, "Muddle Sprite": {"Soothe": 0.01},
    "Stone Warden": {"r_brace": 0.02, "r_skyfall": 0.01}, "Ember Sprite": {"r_spark": 0.02, "r_flame_edge": 0.01},
    "Crag Hawk": {"Sap": 0.01, "r_hawk_eye": 0.02, "Haste": 0.01},
    "Thicket Lurker": {"r_hunters_mark": 0.02, "r_briar_rush": 0.01}, "Spore Puff": {"Snare": 0.01},
    "Sand Skitter": {"r_riptide": 0.02}, "Tidepool Snapper": {"r_shell_crack": 0.02},
    "Obsidian Crawler": {"r_cinder_guard": 0.02}, "Magma Centipede": {"r_magma_breaker": 0.02},
    "Vent Imp": {"Renew": 0.01},
    "Old Bramblehide": {"r_thorn_coat": 1.0}, "Saltwind Hermit": {"Tidecall": 1.0},
    "Mire Queen": {"Drain": 1.0}, "Cinder Matron": {"Kindle": 1.0},
    "Windworn Roc": {"r_gale_step": 1.0}, "Caldera Drake": {"r_scale_ward": 1.0},
}
# the multi-enemy runes (DRAFT rates)
for _enemy, _key, _rate in (("Thicket Lurker", "r_sweep", 0.01), ("Bark Sprite", "r_sweep", 0.01),
                            ("Mire Toad", "r_pierce", 0.01), ("Ember Sprite", "Thornburst", 0.01)):
    RUNE_DROPS.setdefault(_enemy, {})[_key] = _rate
RUNE_STACK = 10

# Slot milestones (owner, 2026-12-19): Pine's level unlocks them.
CLEST_SLOTS_AT = (5, 10, 16, 23, 30)      # 2 -> 7 skill slots
PINE_SLOTS_AT = (8, 15, 22, 29)           # 2 -> 6 spell slots


def rune_name(key):
    if key in RUNE_SKILLS:
        return RUNE_SKILLS[key][0] + " Rune"
    if key in PASSIVE_RUNES:
        return PASSIVE_RUNES[key][0] + " Rune"
    return key + " Rune"


def _rune_table():
    """rune item name -> ("skill"/"spell", key)."""
    out = {rune_name(k): ("skill", k) for k in RUNE_SKILLS}
    out.update({rune_name(k): ("spell", k) for k in RUNE_SPELLS})
    out.update({rune_name(k): ("passive", k) for k in PASSIVE_RUNES})
    return out


def _install_runes(game_module):
    import active_skills
    import lotus
    active_skills.RINGS.setdefault(0, "Rune")
    import battle_skills
    for key, (name, area, weps, attr, sp, cd, power, crit, handler, effect, _n) in RUNE_SKILLS.items():
        active_skills.SKILLS[key] = active_skills.Skill(
            key, name, 0, f"A rune skill from the {area}. Scales with {attr}.", effect,
            sp, cd, weapons=weps, power=power, crit=crit, confirmed=False)
        battle_skills.HANDLERS[key] = handler
    for name, (area, mp, _h, effect, _n) in RUNE_SPELLS.items():
        combat.SPELLS[name] = {"rarity": "Uncommon", "mp": mp, "target": "ally",
                               "desc": effect, "rune": True}
    for rune, (kind, key) in _rune_table().items():
        needs = {"skill": RUNE_SKILLS, "spell": RUNE_SPELLS, "passive": PASSIVE_RUNES}[kind][key][-1]
        lotus.RUNE_RECIPES[rune] = dict(needs)
        for m in _content_modules(game_module):
            m.ITEMS[rune] = ("Rune", "Uncommon", "A rune. Use it from the bag to learn it.")
    for enemy, table in RUNE_DROPS.items():
        if enemy in combat.ENEMIES:
            drops = combat.ENEMIES[enemy].setdefault("drops", {})
            for key, chance in table.items():
                drops[rune_name(key)] = (chance, 1)
    for enemy, key in PASSIVE_RUNE_DROPS.items():
        if enemy in combat.ENEMIES:
            combat.ENEMIES[enemy].setdefault("drops", {})[rune_name(key)] = (PASSIVE_RUNE_DROP, 1)
    # Pine doesn't eat runes
    orig_consumable = lotus.consumable
    lotus.consumable = lambda item: orig_consumable(item) and item not in lotus.RUNE_RECIPES
    try:
        import tui
        tui.set_word_colors({**{r: tui.rarity_color("Uncommon") for r in _rune_table()},
                             **{f"<{n}>": tui.rarity_color("Uncommon") for n in RUNE_SPELLS}})
    except Exception:
        pass


def _rune_mods(game):
    mods = game.mods
    if getattr(mods, "_fat_runes", False):
        return
    mods._fat_runes = True
    ranks = lambda: _fat(game).setdefault("runes", {})
    mods.add("skill.power", source="fatten:rune", fn=lambda v, ctx: v * (
        1 + RANK_POWER * (ranks().get(ctx.get("skill"), 1) - 1)) if ctx.get("skill") in RUNE_SKILLS else v)
    mods.add("skill.sp_cost", source="fatten:rune", fn=lambda v, ctx: max(0, v - (
        ranks().get(ctx.get("skill"), 1) - 1)) if ctx.get("skill") in RUNE_SKILLS else v)
    mods.add("seeker.skill_slots", source="fatten:slots",
             fn=lambda v, ctx: v + sum(game.pine.level >= lv for lv in CLEST_SLOTS_AT))


def _spell_slots(game):
    want = 2 + sum(game.pine.level >= lv for lv in PINE_SLOTS_AT)
    if game.pine.spell_capacity < want:
        game.pine.spell_capacity = want


def can_fuse_rune(game, rune):
    """None if the rune can be fused now, else why not."""
    import lotus
    if not all(game.bag.count(i) >= n for i, n in lotus.RUNE_RECIPES[rune].items()):
        return "Missing ingredients."
    if game.bag.room_for(rune) < 1:
        return "No room in the bag."
    return None


def fuse_rune(game, rune):
    """Fuse a rune item. Returns report lines, or None."""
    if can_fuse_rune(game, rune):
        return None
    import lotus
    for i, n in lotus.RUNE_RECIPES[rune].items():
        game.bag.take(i, n)
    game.bag.add(rune)
    return [f"{rune} acquired.", "Use it from the bag to learn it."]


def can_learn_rune(game, rune):
    """None if using this rune would teach or rank up something."""
    kind, key = _rune_table()[rune]
    rank = _rank(game, key)
    if kind == "passive" and rank:
        return "Already learned."
    if rank >= MAX_RANK:
        return "Already rank III."
    if kind == "spell" and not rank and len(game.pine.spells) >= min(7, game.pine.spell_capacity):
        return "Pine has no free spell slot."
    return None


def learn_rune_item(game, rune):
    """Use a rune from the bag: learn it, or rank it up. Report lines or None."""
    if not game.bag.count(rune) or can_learn_rune(game, rune):
        return None
    game.bag.take(rune)
    kind, key = _rune_table()[rune]
    ranks = _fat(game).setdefault("runes", {})
    rank = ranks.get(key, 0) + 1
    ranks[key] = rank
    _refresh_rune_descs(game)
    if kind == "passive":
        name, _areas, effect, _n = PASSIVE_RUNES[key]
        game.clest.refresh() if hasattr(game.clest, "refresh") else None
        return [f"Clest gained the passive [{name}]!", "Always on.", "", effect]
    if kind == "skill":
        name = RUNE_SKILLS[key][0]
        if rank == 1:
            game.clest.active_skills.add(key)
            return [f"Clest learned [{name}]!", "Equip it in Loadout.", "",
                    RUNE_SKILLS[key][9]]
    else:
        name = key
        if rank == 1:
            if key not in game.pine.spells:
                game.pine.spells.append(key)
            return [f"Pine learned <{name}>!", "", RUNE_SPELLS[key][3]]
    return [f"{name} is now rank {'I' * rank}.",
            f"+{round(RANK_POWER * (rank - 1) * 100)}% power, cheaper to use."]


def _refresh_rune_descs(game):
    """Rune item descriptions: the effect stays ??? until learned once."""
    for rune in _rune_table():
        desc = "\n".join(rune_details(game, rune))
        for m in _content_modules(_gm["module"]):
            if rune in m.ITEMS:
                cls, rarity, _d = m.ITEMS[rune]
                m.ITEMS[rune] = (cls, rarity, desc)


def rune_details(game, rune):
    """Effect lines for the Crucible: hidden until fused once."""
    kind, key = _rune_table()[rune]
    rank = _rank(game, key)
    if kind == "passive":
        name, areas, effect, _n = PASSIVE_RUNES[key]
        lines = [f"Teaches Clest the passive [{name}]", "Always on once learned. No ranks."]
        return lines + ([effect] if rank else ["Effect: ???", "Learn it to find out."])
    if kind == "skill":
        name, area, weps = RUNE_SKILLS[key][:3]
        lines = [f"Teaches Clest [{name}]",
                 "Weapons: " + (", ".join(weps) if weps else "any")]
        effect, cost = RUNE_SKILLS[key][9], f"SP {RUNE_SKILLS[key][4]}"
    else:
        lines = [f"Teaches Pine <{key}>"]
        effect, cost = RUNE_SPELLS[key][3], f"MP {RUNE_SPELLS[key][1]}"
    if rank:
        lines += [effect, cost, f"Rank {'I' * rank}" + ("" if rank >= MAX_RANK
                                                         else f" (another copy: rank {'I' * (rank + 1)})")]
    else:
        lines += ["Effect: ???", "Learn it to find out."]
    return lines


# Skills learned from runes don't use skill points.
def _patch_skill_points():
    import skillweb
    orig = combat.Seeker.skill_points.fget

    def skill_points(self):
        free = sum(1 for k in self.active_skills if k in RUNE_SKILLS)
        return orig(self) + free * skillweb.LEARN_COST - _passive_points(self)
    combat.Seeker.skill_points = property(skill_points)


def cast(self, spell, target=None):
    if spell not in RUNE_SPELLS:
        return _orig["cast"](self, spell, target)
    p = self.pine
    if spell not in p.spells:
        return False
    rank = max(1, _rank(self.game, spell))
    cost = max(0, RUNE_SPELLS[spell][1] - (rank - 1))
    if p.now("MP") < cost:
        self.say(f"Pine is out\nof mana for <{spell}>.", "wait", combat.QUIET)
        return
    p.change("MP", -cost)
    text = RUNE_SPELLS[spell][2](self, 1 + RANK_POWER * (rank - 1))
    self.say(f"Pine: <{spell}>!\n{text}", [spell, "spell"], combat.OURS)


SOOTHE_FOR = ("Poisoned", "Burning", "Bleeding", "Dazzled", "Rooted", "Slowed", "Sapped",
              "Weakened", "Exposed")


def _spell_ai(b):
    """Pine's AI for rune spells: Mend when Clest is hurt, Soothe when she
    carries a nasty status. Others wait for Clest's order."""
    c, p = b.clest, b.pine
    def ok(name):
        return name in p.spells and p.now("MP") >= max(0, RUNE_SPELLS[name][1] - (
            max(1, _rank(b.game, name)) - 1))
    if ok("Soothe") and any(b.statuses.has(c, s) for s in SOOTHE_FOR):
        return "Soothe"
    if ok("Mend") and c.now("HP") < c.most("HP") * SMALL_BELOW:
        return "Mend"
    return None


# extra statuses the runes use
def _rune_status_mods(book, s):
    name, holder, d = s.name, s.holder.name, s.data
    mine = lambda ctx: ctx.get("who") == holder
    on_me = lambda ctx: ctx.get("defender") == holder and ctx.get("kind") in ("attack", "skill")
    out = []
    if name in ("Barkhide", "Scale Ward"):
        out.append(("combat.defense", lambda v, ctx: v + d["df"]
                    if ctx.get("defender") == holder else v))
        if name == "Scale Ward":
            out.append(("stat.resistance", lambda v, ctx: v + 10 if mine(ctx) else v))
    elif name == "Braced":
        def brace(v, ctx):
            if on_me(ctx) and v > 0 and s in book.active:
                cap = max(1, weapons.floor(book.b.clest.most("HP") * d["cap"]))
                book.remove(s)
                return min(v, cap)
            return v
        out.append(("combat.hp_loss", brace))
    elif name == "Marked":
        out.append(("combat.damage", lambda v, ctx: v * d["mul"]
                    if ctx.get("defender") == holder and ctx.get("attacker") == "Clest" else v))
    elif name == "Thorn Coat":
        def thorns(v, ctx):
            b = book.b
            if on_me(ctx) and v > 0 and b.enemy.alive:
                back = max(1, weapons.floor(v * d["frac"]))
                b.enemy.change("HP", -back)
                b.changed(b.enemy, -back)
                b.say(f"Thorn Coat\n{b.enemy.name} -{back} HP", "attack", combat.OURS)
            return v
        out.append(("combat.hp_loss", thorns))
    elif name == "Flame Edge":
        out.append(("combat.damage", lambda v, ctx: v + d["add"]
                    if ctx.get("attacker") == holder and ctx.get("kind") in ("attack", "skill") else v))
    elif name == "Cinder Guard":
        out.append(("stat.resistance", lambda v, ctx: v + d["res"] if mine(ctx) else v))
    elif name == "Hawk Eye":
        out.append(("combat.hit_chance", lambda v, ctx: v * 1.5
                    if ctx.get("attacker") == holder else v))
        out.append(("stat.crit_chance", lambda v, ctx: v + d["crit"] if mine(ctx) else v))
    elif name == "Kindled":
        out.append(("combat.damage", lambda v, ctx: v * d["mul"]
                    if ctx.get("attacker") == holder else v))
    elif name == "Sanctuary":
        out.append(("combat.hp_loss", lambda v, ctx: 0
                    if ctx.get("defender") in d["who"] and ctx.get("kind") != "bleed" else v))
    return out


def _gripped_choose(b):
    if b.statuses.has(b.enemy, "Gripped"):
        return None
    return _orig["choose"](b)


def _inflict(b, name, holder, turns, clock="own", text=None, **data):
    if name == "Burning" and b.statuses.has(holder, "Cinder Guard"):
        b.say(f"{holder.name}\nwon't burn!", "defend", combat.OURS)
        return None
    return _orig["inflict"](b, name, holder, turns, clock, text, **data)


# ---- the Rune Crucible: a new screen in place of the base one
_crucible = {"ctx": None}


class _LotusTui:
    """Stands in for tui inside lotus.py: swaps the Rune Crucible's action."""

    def __init__(self, real):
        self._real = real

    def __getattr__(self, name):
        return getattr(self._real, name)

    def Option(self, label, *a, **kw):
        if label == "Skills" and _crucible["ctx"] and (a or "fn" in kw):
            scr, game, _wild = _crucible["ctx"]
            active = kw.pop("fn", None) or a[0]
            a = a[1:] if a else a
            kw["details"] = "Active Web: skills for battle. Passive Web: always-on " \
                            "passives. Both use Clest's Skill Points."
            return self._real.Option(label, lambda: _skills_chooser(scr, game, active), *a, **kw)
        if label == "Rune Crucible" and _crucible["ctx"]:
            scr, game, wild = _crucible["ctx"]
            kw.pop("fn", None)
            a = a[1:] if a else a
            return self._real.Option(label, lambda: crucible_screen(scr, game, wild), *a, **kw)
        return self._real.Option(label, *a, **kw)


def lotus_run(scr, game, *a, **kw):
    _crucible["ctx"] = (scr, game, kw.get("wild", False))
    try:
        return _orig["lotus_run"](scr, game, *a, **kw)
    finally:
        _crucible["ctx"] = None


def _crucible_open(game):
    q = game.quests["honest_living"]
    return not (q.state == "locked" or (q.state == "active" and q.step < 5))


def crucible_screen(scr, game, wild=False):
    import lotus
    import station
    tui = lotus.tui._real if isinstance(lotus.tui, _LotusTui) else lotus.tui
    gm = _gm["module"]
    frame = tui.Panel(scr, 0, 0, 1, 1, title="Rune Crucible", border="double",
                      border_color="magenta", layout=station.at("frame"))
    frame.dim_below = True
    info = tui.InfoPanel(scr, 0, 0, 1, 1, title="Recipe", center_headings=True,
                         layout=station.at("info"))
    art = tui.Panel(scr, 0, 0, 1, 1, border=None, layout=station.at("mid"))
    art.write(art.ih // 2, "Rune Crucible", fg="magenta", align="center")
    table = _rune_table()

    def make(rune):
        def go():
            if rune == "Ward Rune":
                if lotus.fuse(game, rune, wild=wild):
                    tui.report(scr, [f"{rune} acquired.", "Use it from Inventory to learn its spell."],
                               title="Rune Crucible")
                return -1
            lines = fuse_rune(game, rune)
            if lines:
                tui.sfx("quest")
                tui.report(scr, lines, title="Rune Crucible")
                game.save_now()
            return -1
        return go

    def options():
        opts = []
        for rune, needs in lotus.RUNE_RECIPES.items():
            if rune not in game.known_recipes:
                continue
            if rune == "Ward Rune":
                data = combat.SPELLS["Ward"]
                effects = ["Learn <Ward>", f"Cost: {data['mp']} MP", data["desc"]]
                ok = lotus.can_fuse(game, rune) and _crucible_open(game)
            else:
                effects = rune_details(game, rune)
                why = can_fuse_rune(game, rune)
                ok = why is None and _crucible_open(game)
                if why and why != "Missing ingredients.":
                    effects = effects + ["", why]
            details = station.recipe_details(rune, needs, game.bag, gm.ITEMS, effects)
            opts.append(tui.ItemOption(rune, "", None, fn=make(rune), rarity=gm.ITEMS[rune][1],
                                       enabled=ok, details=details))
        if not opts:
            opts.append(tui.Option("No recipes yet", enabled=False,
                                   desc="Hold one of each ingredient to discover a recipe."))
        opts.append(tui.Option("Back", lambda: -1))
        return opts
    try:
        tui.Menu(scr, 0, 0, 1, 1, options(), title="Recipes", border_color="magenta",
                 layout=station.at("list"), desc_panel=info).run()
    finally:
        for panel in (art, info, frame):
            panel.close()
        scr.invalidate()
        scr.render()
    return None


# ===================================================== 6b. PASSIVES
# The Passive Web (COMBAT_DESIGN.md): its own circle with the four
# attribute roots, branches outward and hybrids between them. It shares
# the active web's Skill Point pool; passives have no slots and no ranks
# and are always on once learned. Plus PASSIVE RUNES, one every two areas
# (owner, 2026-12-19: overrides the doc's "no passive runes"), learned
# from the bag like the other runes, costing no Skill Points.

# key: (name, x, y, effect). Names and effects DRAFT.
PASSIVE_NODES = {
    "BRU": ("Brutality", 0, -7, "Root: raw combat power."),
    "DEX": ("Dexterity", 7, 0, "Root: precision and agility."),
    "VIT": ("Vitality", 0, 7, "Root: defense and health."),
    "TEN": ("Tenacity", -7, 0, "Root: determination."),
    "p_heavy_hands": ("Heavy Hands", 0, -19, "Clest deals 5% more damage."),
    "p_steady_aim": ("Steady Aim", 19, 0, "ACC +8."),
    "p_thick_skin": ("Thick Skin", 0, 19, "Max HP +10%."),
    "p_deep_breath": ("Deep Breath", -19, 0, "+1 SP every round in battle."),
    "p_bonebreaker": ("Bonebreaker", 0, -31, "Critical hits deal x1.7 instead of x1.5."),
    "p_opportunist": ("Opportunist", 22, -22, "+15% damage to an enemy with a debuff."),
    "p_keen_edge": ("Keen Edge", 31, 0, "Crit chance +5%."),
    "p_light_feet": ("Light Feet", 22, 22, "EVA +3, SPD +1."),
    "p_iron_will": ("Iron Will", 0, 31, "25% chance to shrug off a Stun."),
    "p_second_skin": ("Second Skin", -22, 22, "Start every battle with Ward 8."),
    "p_grit": ("Grit", -31, 0, "+15% damage while below half HP."),
    "p_bloodlust": ("Bloodlust", -22, -22, "Heal 5% of max HP after winning a fight."),
    "p_overpower": ("Overpower", 0, -43, "Clest's hits ignore 3 of the enemy's DEF."),
    "p_flow": ("Flow", 43, 0, "After a critical hit, the next skill costs 3 less SP."),
    "p_warm_blood": ("Warm Blood", 0, 43, "Healing Clest receives is 20% stronger."),
    "p_last_light": ("Last Light", -43, 0, "Once per battle, survive a killing blow at 1 HP."),
}
PASSIVE_EDGES = (
    ("BRU", "DEX"), ("DEX", "VIT"), ("VIT", "TEN"), ("TEN", "BRU"),
    ("BRU", "p_heavy_hands"), ("DEX", "p_steady_aim"), ("VIT", "p_thick_skin"),
    ("TEN", "p_deep_breath"),
    ("p_heavy_hands", "p_bonebreaker"), ("p_steady_aim", "p_keen_edge"),
    ("p_thick_skin", "p_iron_will"), ("p_deep_breath", "p_grit"),
    ("p_heavy_hands", "p_opportunist"), ("p_opportunist", "p_steady_aim"),
    ("p_steady_aim", "p_light_feet"), ("p_light_feet", "p_thick_skin"),
    ("p_thick_skin", "p_second_skin"), ("p_second_skin", "p_deep_breath"),
    ("p_deep_breath", "p_bloodlust"), ("p_bloodlust", "p_heavy_hands"),
    ("p_bonebreaker", "p_overpower"), ("p_keen_edge", "p_flow"),
    ("p_iron_will", "p_warm_blood"), ("p_grit", "p_last_light"),
)
# base attribute needed (PROPOSED): ring 1 10, ring 2 13 (hybrids 12 in
# both), ring 3 16
PASSIVE_REQUIREMENTS = {
    "p_heavy_hands": {"BRU": 10}, "p_steady_aim": {"DEX": 10},
    "p_thick_skin": {"VIT": 10}, "p_deep_breath": {"TEN": 10},
    "p_bonebreaker": {"BRU": 13}, "p_keen_edge": {"DEX": 13},
    "p_iron_will": {"VIT": 13}, "p_grit": {"TEN": 13},
    "p_opportunist": {"BRU": 12, "DEX": 12}, "p_light_feet": {"DEX": 12, "VIT": 12},
    "p_second_skin": {"VIT": 12, "TEN": 12}, "p_bloodlust": {"TEN": 12, "BRU": 12},
    "p_overpower": {"BRU": 16}, "p_flow": {"DEX": 16},
    "p_warm_blood": {"VIT": 16}, "p_last_light": {"TEN": 16},
}

# Passive runes: key: (name, areas, effect, recipe)
PASSIVE_RUNES = {
    "pr_bark_heart": ("Bark Heart", "Lush Expanse and Looming Forest", "DEF +2.",
                      {"Bark Chip": 4, "Ironbark": 2, "Flower Essence": 2}),
    "pr_ember_blood": ("Ember Blood", "Mucky Swamp and Charred Hillside",
                       "Poison and Burning hurt Clest half as much.",
                       {"Toad Gland": 2, "Ember Shard": 2, "Swamp Lily": 1}),
    "pr_light_sleeper": ("Light Sleeper", "Hollowroot Weald and Saltwind Coast",
                         "Rest ambushes 20% less likely; EVA +3.",
                         {"Lurker Hide": 1, "Driftwood": 2, "Cap Mushroom": 2}),
    "pr_mire_patience": ("Mire Patience", "Sunken Fen and Ember Ridge",
                         "Each Regen stack heals 1 more.",
                         {"Peat": 2, "Reed Fiber": 2, "Obsidian Shard": 2}),
    "pr_drakeheart": ("Drakeheart", "Briar Pass and Cinder Caldera",
                      "Below 30% HP: +20% damage and RES +10.",
                      {"Heather Sprig": 2, "Slag Lump": 2, "Ember Glass": 1}),
    "pr_windborne": ("Windborne", "Windworn Highlands",
                     "Speed bonus: Clest's extra turns come sooner (threshold 8 -> 7).",
                     {"Hawk Feather": 4, "Dewsilk": 2, "Raw Iron Ore": 2}),
}
PASSIVE_RUNE_DROPS = {
    "Bark Sprite": "pr_bark_heart", "Mire Toad": "pr_ember_blood",
    "Thicket Lurker": "pr_light_sleeper", "Reed Stalker": "pr_mire_patience",
    "Magma Centipede": "pr_drakeheart", "Crag Hawk": "pr_windborne",
}
PASSIVE_RUNE_DROP = 0.01
ENEMY_DEBUFFS_ALL = ("Poisoned", "Burning", "Bleeding", "Exposed", "Slowed", "Dazzled",
                     "Blunted", "Marked", "Stunned", "Gripped")


def has_passive(game, key):
    s = _fat(game)
    return key in s.get("passives", ()) or s.get("runes", {}).get(key, 0) > 0


def _passive_points(self):
    """Skill points: web passives cost from the same pool as active skills."""
    import skillweb
    return len(_fat(self.game).get("passives", ())) * skillweb.LEARN_COST if \
        getattr(self, "game", None) is not None else 0


def passive_tree(game):
    import skillweb
    c = game.clest
    learned = set(_fat(game).get("passives", ())) & set(PASSIVE_NODES)
    return skillweb.SkillTree(PASSIVE_NODES, PASSIVE_EDGES, weapons.ATTRS, learned=learned,
                              points=c.skill_points, attrs=c.attrs,
                              requirements=PASSIVE_REQUIREMENTS)


def open_passives(scr, game):
    import skillweb
    tree = passive_tree(game)
    with scr.lock:
        view = skillweb.SkillWebView(scr, tree)
        view.frame.title = "Passives"
    try:
        view.run()
    finally:
        _fat(game)["passives"] = sorted(tree.learned - set(tree.roots))
        game.clest.refresh() if hasattr(game.clest, "refresh") else None


def _skills_chooser(scr, game, active_fn):
    tui = _gm["module"].tui

    def passives():
        open_passives(scr, game)
        game.save_now()
        return -1
    tui.Menu(scr, 8, 8, 20, 5, [
        tui.Option("Active Web", lambda: (active_fn(), -1)[1],
                   desc="Clest learns active skills.",
                   details="Skills she uses in battle, from her loadout."),
        tui.Option("Passive Web", passives, desc="Clest learns passives.",
                   details="Always on once learned. Same Skill Points as the active web."),
        tui.Option("Back", lambda: -1, desc="Never mind."),
    ], title="Skills", border_color="yellow",
        layout=lambda c, r: ((c - 22) // 2, (r - 7) // 2, 22, 7)).run()
    return None


def _passive_mods(game):
    mods = game.mods
    if getattr(mods, "_fat_passives", False):
        return
    _ensure_cap(game)
    mods._fat_passives = True
    has = lambda k: has_passive(game, k)
    me = lambda: game.clest.name
    who_me = lambda ctx: ctx.get("who") == me()
    battle = lambda: getattr(mods, "_fat_battle", None)
    src = "fatten:passive"

    def dmg(v, ctx):
        if ctx.get("attacker") != me():
            return v
        c = game.clest
        frac = c.now("HP") / max(1, c.most("HP"))
        if has("p_heavy_hands"):
            v *= 1.05
        if has("p_grit") and frac < 0.5:
            v *= 1.15
        if has("pr_drakeheart") and frac < 0.3:
            v *= 1.2
        b = battle()
        if has("p_opportunist") and b is not None and b.enemy.alive and \
                any(b.statuses.has(b.enemy, s) for s in ENEMY_DEBUFFS_ALL):
            v *= 1.15
        return v
    mods.add("combat.damage", fn=dmg, source=src)
    mods.add("weapon.accuracy", source=src,
             fn=lambda v, ctx: v + 8 if has("p_steady_aim") else v)
    mods.add("stat.max_hp", source=src,
             fn=lambda v, ctx: v * 1.1 if who_me(ctx) and has("p_thick_skin") else v)

    def crit_mul(v, ctx):
        if ctx.get("attacker") != me():
            return v
        b = battle()
        if b is not None:
            b._fat_crits = getattr(b, "_fat_crits", 0) + 1
        return v + 0.2 if has("p_bonebreaker") else v
    mods.add("combat.crit_multiplier", fn=crit_mul, source=src)
    mods.add("stat.crit_chance", source=src,
             fn=lambda v, ctx: v + 0.05 if who_me(ctx) and has("p_keen_edge") else v)
    mods.add("stat.evasion", source=src, fn=lambda v, ctx: v + 3 * (
        has("p_light_feet") + has("pr_light_sleeper")) if who_me(ctx) else v)
    mods.add("stat.spd", source=src,
             fn=lambda v, ctx: v + 1 if who_me(ctx) and has("p_light_feet") else v)
    mods.add("combat.defense", source=src, fn=lambda v, ctx: max(0.0, v - 3)
             if has("p_overpower") and ctx.get("attacker") == me() else v)
    mods.add("stat.defense", source=src,
             fn=lambda v, ctx: v + 2 if who_me(ctx) and has("pr_bark_heart") else v)

    def res(v, ctx):
        c = game.clest
        if who_me(ctx) and has("pr_drakeheart") and c.now("HP") < c.most("HP") * 0.3:
            return v + 10
        return v
    mods.add("stat.resistance", fn=res, source=src)

    def flow(v, ctx):
        b = battle()
        return max(0, v - 3) if has("p_flow") and b is not None and \
            getattr(b, "_fat_flow", False) else v
    mods.add("skill.sp_cost", fn=flow, source=src)

    def last_light(v, ctx):
        b = battle()
        hp = ctx.get("hp", 0)
        if has("p_last_light") and b is not None and ctx.get("defender") == me() and \
                hp > 1 and v >= hp and not getattr(b, "_fat_last_light", False):
            b._fat_last_light = True
            b.say("Last Light!\nClest holds on at 1 HP.", "defend", combat.OURS)
            return hp - 1
        return v
    mods.add("combat.hp_loss", fn=last_light, source=src)
    mods.add("rest.vulnerability", source=src,
             fn=lambda v, ctx: v * 0.8 if has("pr_light_sleeper") else v)


def _passive_battle_start(b):
    g = b.game
    if has_passive(g, "p_second_skin"):
        b.ward = max(b.ward, 8)
    if has_passive(g, "pr_windborne") and b.clest.speed_threshold:
        b._fat_threshold = b.clest.speed_threshold
        b.clest.speed_threshold = max(1, b.clest.speed_threshold - 1)


def _passive_battle_end(b):
    g = b.game
    if getattr(b, "_fat_threshold", None):
        b.clest.speed_threshold = b._fat_threshold
        b._fat_threshold = None
    if has_passive(g, "p_bloodlust") and not b.enemy.alive and b.clest.alive:
        b.clest.change("HP", max(1, weapons.floor(b.clest.most("HP") * 0.05)))


def _passive_round(b):
    if has_passive(b.game, "p_deep_breath") and b.clest.alive and b.result is None:
        b.clest.change("SP", 1)


def _heal(self, target, amount, source):
    if target is self.clest and has_passive(self.game, "p_warm_blood"):
        amount = round(amount * 1.2)
    return _orig["heal"](self, target, amount, source)


def _status_add(self, name, holder, turns, clock="own", **data):
    b = self.b
    if name == "Stunned" and holder is b.clest and has_passive(b.game, "p_iron_will") \
            and b.rng.random() < 0.25:
        b.say("Iron Will!\nClest won't be Stunned.", "defend", combat.OURS)
        return None
    return _orig["status_add"](self, name, holder, turns, clock, **data)


def _skill_use(b, key):
    pending = getattr(b, "_fat_flow", False)
    seen = getattr(b, "_fat_crits", 0)
    _orig["skill_use"](b, key)
    crits = getattr(b, "_fat_crits", 0)
    if pending:
        b._fat_flow = crits > seen          # spent; only a new crit re-arms it
    elif crits > seen:
        b._fat_flow = True


def _ember_blood_inflict(b, name, holder, turns, clock="own", text=None, **data):
    if name in ("Poisoned", "Burning") and holder is b.clest and \
            has_passive(b.game, "pr_ember_blood") and "dmg" in data:
        data["dmg"] = max(1, data["dmg"] // 2)
    return _orig["inflict_eb"](b, name, holder, turns, clock, text, **data)


# ============================================= PINE'S HP (owner)
# 2026-12-19 morning: "pine no longer has HP" (his HP was removed).
# 2026-12-19 later, with fights against up to 3 enemies: "bring him back".
# squads.py has the new rules (knocked out, not a defeat; he gets back
# up). Saves from the hours without it get his HP back here, full.
def _strip_pine_hp(game):
    """(Name kept for the callers.) Give Pine his HP back if a save lost it."""
    p = game.pine
    if "HP" not in p.stats:
        top = 80 + PINE_LEVEL_GAIN["HP"] * max(0, p.level - 1)
        p.stats = {"HP": [top, top], **p.stats}


# ================================================================ install
_installed = False


def _rune_branches(orig):
    """Rune skills aren't on the Active Web: colour them by their
    attribute (the battle skill panel asks every equipped skill)."""
    def branches(self, key):
        if key not in self.neighbors and key in RUNE_SKILLS:
            attr = RUNE_SKILLS[key][3]
            return (attr,) if attr in self.roots else self.roots[:1]
        return orig(self, key)
    return branches


def install(game_module=None):
    global _installed
    if _installed:
        return
    _installed = True
    import skillweb
    skillweb.SkillTree.branches = _rune_branches(skillweb.SkillTree.branches)
    E.LEVEL_ATK, E.LEVEL_HP = LEVEL_ATK, LEVEL_HP
    lotus.LEVEL_GAIN.clear()
    lotus.LEVEL_GAIN.update(PINE_LEVEL_GAIN)
    _orig.update(make_enemy=combat.make_enemy, damage=combat.Battle.damage,
                 play_turn=combat.Battle.play_turn, end_round=combat.Battle.end_round)
    combat.make_enemy = make_enemy
    combat.Battle.damage = damage
    combat.Battle.play_turn = play_turn
    combat.Battle.end_round = end_round
    _boss_skills()
    # 2. healing and MP
    _orig.update(keeper_ai=combat.Battle.keeper_ai)
    combat.Battle.keeper_ai = keeper_ai
    _install_brews(game_module)
    # 3. rest
    _gm["module"] = game_module
    _install_camp_items(game_module)
    # 4. weakening
    import battle_skills
    _orig.update(modifiers=battle_skills._modifiers, battle_init=combat.Battle.__init__,
                 battle_finish=combat.Battle.finish)
    battle_skills._modifiers = _status_modifiers
    combat.Battle.__init__ = battle_init
    combat.Battle.finish = battle_finish
    _install_weakening(game_module)
    # 5. recipes, armor, bags, money
    _install_gear(game_module)
    # 6. runes
    _install_runes(game_module)
    _patch_skill_points()
    _orig.update(cast=combat.Battle.cast, choose=E.choose, inflict=E.inflict,
                 lotus_run=lotus.run)
    combat.Battle.cast = cast
    E.choose = _gripped_choose
    E.inflict = _inflict
    lotus.run = lotus_run
    if not isinstance(lotus.tui, _LotusTui):
        lotus.tui = _LotusTui(lotus.tui)
    # 6b. passives
    import battle_skills
    _orig.update(heal=combat.Battle.heal, status_add=battle_skills.StatusBook.add,
                 skill_use=battle_skills.use, inflict_eb=E.inflict)
    combat.Battle.heal = _heal
    battle_skills.StatusBook.add = _status_add
    battle_skills.use = _skill_use_area(_skill_use)
    E.inflict = _ember_blood_inflict
    _lazy_game(game_module)


def _patch_game(game_module):
    """Game methods. testing.py installs the test content before it
    defines Game, so this runs once the first QuestLog is made (as
    sidequests.py does)."""
    G = getattr(game_module, "Game", None)
    if G is None or G.__dict__.get("_fat_patched"):
        return
    G._fat_patched = True
    _orig.update(feed=G.feed, regen=G.regen, game_init=G.__init__)
    G.feed = feed
    G.regen = regen

    def __init__(self, *a, **kw):
        _orig["game_init"](self, *a, **kw)
        _gm["game"] = self
        _strip_pine_hp(self)
        _rest_mods(self)
        _rune_mods(self)
        _passive_mods(self)
        _spell_slots(self)
    G.__init__ = __init__
    # the game being built when this patch ran missed __init__: every
    # ambush roll asks for g.context() first, so hook the mods in there
    _orig["context"] = G.context

    def context(self, *a, **kw):
        _gm["game"] = self
        _strip_pine_hp(self)
        _rest_mods(self)
        _rune_mods(self)
        _passive_mods(self)
        _spell_slots(self)
        return _orig["context"](self, *a, **kw)
    G.context = context
    # 3. rest
    S = getattr(game_module, "GameScreen", None)
    if S is not None:
        _orig.update(camp_screen=S.camp, rest_screen=S.rest, battle_lines=S.battle_lines)
        S.camp = camp_screen
        S.rest = rest_screen
        S.battle_lines = staticmethod(battle_lines)
    # 5. practiced recipes, defeat costs copper
    _orig.update(acquire=G.acquire, recover_defeat=G.recover_defeat)
    G.acquire = acquire
    G.recover_defeat = recover_defeat
    B = getattr(game_module, "Bag", None)
    if B is not None:
        limit = B.stack_limit

        def stack_limit(name):
            kind = game_module.ITEMS.get(name, ("",))[0]
            if kind == "Consumable":
                return CONSUMABLE_STACK
            if kind == "Rune":
                return RUNE_STACK
            return limit(name)
        B.stack_limit = staticmethod(stack_limit)
        # 6. rune items: "use" from the bag learns them
        orig_options = B.options

        def options(self, *a, **kw):
            game = _gm.get("game")
            if game is not None:
                _refresh_rune_descs(game)
            out = orig_options(self, *a, **kw)
            screen = _gm.get("screen")
            if game is not None and screen is not None:
                for o in out:
                    if getattr(o, "name", None) in _rune_table():
                        o.fn = _rune_user(screen, o.name)
                        why = can_learn_rune(game, o.name)
                        o.details = (o.details + "\n\n" if o.details else "") + (
                            why or "enter: learn")
            return out
        B.options = options
    if S is not None:
        orig_inventory = S.inventory

        def inventory(self, *a, **kw):
            _gm["screen"] = self
            _gm["game"] = self.game
            try:
                return orig_inventory(self, *a, **kw)
            finally:
                _gm["screen"] = None
        S.inventory = inventory


def _lazy_game(game_module):
    if game_module is None:
        return
    import quests as questlib
    orig = questlib.QuestLog.__init__

    def __init__(self, *a, **kw):
        _patch_game(game_module)
        orig(self, *a, **kw)
    questlib.QuestLog.__init__ = __init__
