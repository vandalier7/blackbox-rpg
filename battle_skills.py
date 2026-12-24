"""battle_skills.py - status effects and Clest's active skills in battle.

Everything here changes numbers through the game's modification API
(mods.py), never by editing a formula. A status adds its modifiers under
the source "status:<id>" when it starts and removes that source when it
ends, so nothing outlives the battle (Battle.finish clears the rest).

Mod keys used (see combat.py for where each is applied):

    attr.BRU / attr.DEX / attr.VIT / attr.TEN   Clest's attributes in use
    stat.resistance  stat.evasion  stat.crit_chance  (ctx: who)
    combat.damage    raw damage before Ward/DEF/RES (ctx: attacker, defender, kind)
    combat.defense   combat.resistance           a defender's DEF / RES
    combat.hp_loss   the final HP loss (ctx: ..., hp = defender's HP before it)
    skill.sp_cost    skill.cooldown   skill.power  (ctx: skill)

Statuses tick on a clock:
    "own"    the end of each of the holder's own turns. A status the holder
             gives itself on its turn doesn't count that turn (like
             cooldowns, COMBAT_DESIGN.md).
    "enemy"  the end of each enemy turn (Clest's guards and stances).
    "round"  the end of each round (Bleeding, Fortress's healing).
Extra speed turns count as turns: the design leaves that open, and this
matches how cooldowns already count them.

The skill numbers live in active_skills.py; what each skill *does* is the
handler of the same key in HANDLERS below.
"""

import itertools
from statuses import DEBUFFS, LOSES_TURN, BLEED_DAMAGE, BLEED_CAP

import active_skills
import weapons

SKILL_SLOTS = 2        # COMBAT_DESIGN: Clest starts with 2 active slots...
MAX_SKILL_SLOTS = 7    # ...up to 7. Slot milestones are undecided: mod key
                       # "seeker.skill_slots" raises them.


_ids = itertools.count(1)


class Status:
    def __init__(self, name, holder, turns, clock, skip=False, **data):
        self.id = next(_ids)
        self.name, self.holder = name, holder
        self.turns, self.clock, self.skip = turns, clock, skip
        self.data = data
        self.source = f"status:{self.id}:{name}"


class StatusBook:
    """The statuses alive in one battle."""

    def __init__(self, battle):
        self.b = battle
        self.active = []

    @property
    def mods(self):
        return self.b.game.mods

    # ---- queries
    def get(self, holder, name):
        return next((s for s in self.active if s.holder is holder and s.name == name), None)

    def has(self, holder, name):
        return self.get(holder, name) is not None

    def of(self, holder):
        return [s for s in self.active if s.holder is holder]

    # ---- adding and removing
    def add(self, name, holder, turns, clock="own", **data):
        """Start a status (replacing the same one on that holder: nothing
        stacks except Bleeding). Returns it, or None if it was resisted."""
        if name == "Stunned" and self.has(holder, "Steadfast"):
            return None
        old = self.get(holder, name)
        if name == "Bleeding" and old:
            old.data["stacks"] = min(BLEED_CAP, old.data["stacks"] + 1)
            old.turns = max(old.turns, turns)
            return old
        if old:
            self.remove(old)
        skip = clock == "own" and self.b.acting is holder
        s = Status(name, holder, turns, clock, skip, **data)
        if name == "Bleeding":
            s.data.setdefault("stacks", 1)
        self.active.append(s)
        for key, fn in _modifiers(self, s):
            self.mods.add(key, fn=fn, source=s.source)
        return s

    def remove(self, status):
        if status in self.active:
            self.active.remove(status)
        self.mods.remove_source(status.source)

    def cleanse(self, holder):
        """Remove a holder's debuffs; returns their names."""
        gone = [s for s in self.of(holder) if s.name in DEBUFFS]
        for s in gone:
            self.remove(s)
        return [s.name for s in gone]

    def clear(self):
        for s in list(self.active):
            self.remove(s)

    # ---- the clocks
    def skips_turn(self, fighter):
        """Own-turn effects expire in end_turn, including on skipped turns."""
        for name in LOSES_TURN:
            s = self.get(fighter, name)
            if s:
                if s.clock != "own":
                    self.remove(s)
                return name
        return None

    def end_turn(self, fighter):
        for s in list(self.active):
            if s.clock == "own" and s.holder is fighter:
                self._tick(s)
            elif s.clock == "enemy" and fighter is self.b.enemy and s.holder is not fighter:
                self._tick(s)

    def end_round(self):
        b = self.b
        for s in list(self.active):
            if s.clock != "round":
                continue
            if s.holder.alive and s.name == "Bleeding":
                dmg = b.damage(b.clest, s.holder, BLEED_DAMAGE * s.data["stacks"], kind="bleed")
                tick = getattr(getattr(b, "fx", None), "on_status_tick", None)
                if dmg and tick:
                    tick(s.holder, s.name)
                b.say(f"Bleeding\n{s.holder.name} -{dmg} HP", "attack", "green")
            elif s.holder.alive and s.name == "Fortress":
                got = b.heal(s.holder, weapons.floor(s.data["heal"]), "Fortress")
                if got:
                    b.say(f"Fortress\n{s.holder.name} +{got} HP", "heal", "green")
            self._tick(s)

    def _tick(self, s):
        if s.skip:
            s.skip = False
            return
        s.turns -= 1
        if s.turns <= 0:
            self.remove(s)

    # ---- reactions to an enemy attack on Clest
    def after_enemy_attack(self, target, landed):
        """Riposte answers a miss; Counterguard answers each hit; Deflect
        returns what it stopped."""
        b = self.b
        c, e = b.clest, b.enemy
        if target is not c or not e.alive:
            return
        riposte = self.get(c, "Riposte")
        if riposte and not landed:
            self.remove(riposte)
            strike(b, active_skills.SKILLS["riposte"], "Riposte!")
        counter = self.get(c, "Counter")
        if counter and landed and c.alive:
            strike(b, active_skills.SKILLS["counter"], "Counterguard!")
        deflect = self.get(c, "Deflect")
        if deflect and deflect.data.get("stopped") is not None:
            back = weapons.floor(deflect.data["stopped"] / 2)
            self.remove(deflect)
            dmg = b.damage(c, e, back, kind="bleed") if back else 0
            b.say(f"Deflected!\n{e.name} -{dmg} HP", "defend", "green")


def _who(ctx):
    return ctx.get("who")


def _modifiers(book, s):
    """(mod key, fn) pairs for a status. Each fn checks its context, so a
    modifier only touches its holder."""
    name, holder, d = s.name, s.holder.name, s.data
    mine = lambda ctx: _who(ctx) == holder
    defending = lambda ctx: ctx.get("defender") == holder
    hit_on_me = lambda ctx: defending(ctx) and ctx.get("kind") in ("attack", "skill")
    out = []
    if name == "Guarded":
        out.append(("combat.damage", lambda v, ctx: v * (1 - d["cut"]) if hit_on_me(ctx) else v))
    elif name == "Exposed":
        out.append(("combat.defense", lambda v, ctx: v * 0.5 if defending(ctx) else v))
    elif name == "Roar":
        out.append(("attr.BRU", lambda v, ctx: v + d["bru"] if mine(ctx) else v))
    elif name == "Defiance":
        out.append(("stat.resistance", lambda v, ctx: v + 15 if mine(ctx) else v))
    elif name == "Riposte":
        out.append(("stat.evasion", lambda v, ctx: v + d["eva"] if mine(ctx) else v))
    elif name == "Berserk":
        out.append(("attr.BRU", lambda v, ctx: v * 1.5 if mine(ctx) else v))
        out.append(("stat.crit_chance", lambda v, ctx: v + 0.20 if mine(ctx) else v))
        out.append(("combat.defense", lambda v, ctx: v * 0.5 if defending(ctx) else v))
    elif name == "Last Stand":
        out.append(("skill.sp_cost", lambda v, ctx: 0))
        out.append(("attr.BRU", lambda v, ctx: v + d["ten"] if mine(ctx) else v))
        out.append(("attr.DEX", lambda v, ctx: v + d["ten"] if mine(ctx) else v))
    elif name == "Unbroken":
        def survive(v, ctx):
            hp = ctx.get("hp", 0)
            if defending(ctx) and hp > 1 and v >= hp and s in book.active:
                book.remove(s)
                book.b.say("Unbroken!\nClest holds on at 1 HP.", "defend", "green")
                return hp - 1
            return v
        out.append(("combat.hp_loss", survive))
    elif name == "Endure":
        def spend_sp(v, ctx):
            if not (defending(ctx) and v > 0):
                return v
            taken = min(v // 2, book.b.clest.now("SP"))
            book.b.clest.change("SP", -taken)
            return v - taken
        out.append(("combat.hp_loss", spend_sp))
    elif name == "Deflect":
        def stop(v, ctx):
            if hit_on_me(ctx) and ctx.get("kind") == "attack" and d.get("stopped") is None:
                d["stopped"] = v
                return 0
            return v
        out.append(("combat.hp_loss", stop))
    return out


# ---------------------------------------------------------------- skills

def sp_cost(b, skill):
    return max(0, round(b.game.mods.apply("skill.sp_cost", skill.sp, b.ctx(skill=skill.key))))


def cooldown(b, skill):
    return max(0, round(b.game.mods.apply("skill.cooldown", skill.cooldown, b.ctx(skill=skill.key))))


def power(b, skill):
    c = b.clest
    raw = skill.damage(c.effective_attrs(), c.weapon.cls,
                       attack=c.atk,
                       hp_frac=c.now("HP") / max(1, c.most("HP")), defense=c.defense)
    return max(0.0, float(b.game.mods.apply("skill.power", raw, b.ctx(skill=skill.key))))


def why_not(b, key):
    """Why Clest can't use this skill now (None if she can)."""
    skill = active_skills.SKILLS[key]
    c = b.clest
    if not skill.usable_with(c.weapon.cls):
        return f"Needs {' / '.join(skill.weapons)}."
    if b.cooldowns.get(key):
        return f"Ready in {b.cooldowns[key]} turn{'s' if b.cooldowns[key] > 1 else ''}."
    if skill.once_per_battle and key in b.used_once:
        return "Once per battle."
    frac = c.now("HP") / max(1, c.most("HP"))
    if key == "second_wind" and frac >= 0.5:
        return "Only below 50% HP."
    if key == "last_stand" and frac >= 0.25:
        return "Only below 25% HP."
    if not getattr(b, "_prepaid_sp", False) and c.now("SP") < sp_cost(b, skill):
        return f"Needs {sp_cost(b, skill)} SP."
    return None


def strike(b, skill, label, crit_bonus=None, pierce=False, sure=False, multiplier=1.0):
    """One hit of a skill. Returns (landed, critical, damage)."""
    c, e = b.clest, b.enemy
    if not e.alive:
        return False, False, 0
    if not sure and not b.hits(c, e):
        b.say(f"{label}\nClest misses!", "miss", "red")
        return False, False, 0
    bonus = skill.crit / 100 if crit_bonus is None else crit_bonus
    crit = b.crits(c, e, bonus)
    b.impact(e)
    dmg = b.damage(c, e, power(b, skill) * multiplier, kind="skill", crit=crit, pierce=pierce)
    head = f"{label} CRITICAL!" if crit else label
    b.say(f"{head}\n{e.name} -{dmg} HP", "attack", "green")
    return True, crit, dmg


def use(b, key):
    """Clest uses a skill on her turn. Assumes why_not() was None."""
    skill = active_skills.SKILLS[key]
    c = b.clest
    if not getattr(b, "_prepaid_sp", False):
        c.change("SP", -sp_cost(b, skill))
    b.cooldowns[key] = cooldown(b, skill)
    b.cast_this_turn = key
    if skill.once_per_battle:
        b.used_once.add(key)
    if getattr(b, "_declared_targeted", False) and not b.enemy.alive:
        b.say(f"[{skill.name}]\nClest misses!", "miss", "red")
        return
    previous = getattr(b, "_executing_skill", None)
    b._executing_skill = key
    try:
        on_cast = getattr(getattr(b, "fx", None), "on_skill_cast", None)
        if on_cast:
            on_cast(key)
        HANDLERS[key](b, skill, f"[{skill.name}]")
    finally:
        b._executing_skill = previous


def _say(b, text, icon="spell"):
    b.say(text, icon, "green")


def _hit(b, skill, label, **kw):
    return strike(b, skill, label, **kw)


def _multi(b, skill, label, hits, *, follow=False, after=None, streak_bonus=0.0):
    """Aim at launch, but resolve damage and on-hit effects at contact."""
    c, e = b.clest, b.enemy
    play = getattr(getattr(b, "fx", None), "play_skill_chain", None)
    landed = False
    streak = 0
    # Several swings can launch before contact. Only hits call impact().
    pending = []

    def aim():
        nonlocal landed, streak
        landed = (follow and landed) or b.hits(c, e)
        if landed:
            pending.append(1 + streak * streak_bonus)
        streak = streak + 1 if landed else 0
        return landed

    def impact():
        crit = b.crits(c, e, skill.crit / 100)
        dmg = b.damage(c, e, power(b, skill) * pending.pop(0), kind="skill", crit=crit)
        if after and e.alive:
            after(crit)
        return crit, dmg

    if play and e.alive:
        play(skill, e, hits, aim, impact)
        return
    for _ in range(hits):
        if not e.alive:
            break
        landed, crit, _ = _hit(b, skill, label, sure=follow and landed,
                               multiplier=1 + streak * streak_bonus)
        streak = streak + 1 if landed else 0
        if after and landed and e.alive:
            after(crit)


def _slam(b, skill, label):
    landed, _, _ = _hit(b, skill, label)
    if landed and b.enemy.alive:
        if b.statuses.add("Stunned", b.enemy, 1):
            _say(b, f"{b.enemy.name}\nis Stunned!", "alert")


def _roar(b, skill, label):
    c = b.clest
    missing = 1 - c.now("HP") / max(1, c.most("HP"))
    bonus = c.effective_attrs()["TEN"] * (0.5 + missing)
    b.statuses.add("Roar", c, 2, bru=bonus)
    _say(b, f"{label}\nBRU +{bonus:.1f} for 2 turns.")


def _defiance(b, skill, label):
    gone = b.statuses.cleanse(b.clest)
    b.statuses.add("Defiance", b.clest, 3)
    _say(b, f"{label}\n+15% RES" + (f", shrugs off {', '.join(gone)}" if gone else "") + ".")


def _guard(b, skill, label):
    _hit(b, skill, label)
    b.statuses.add("Guarded", b.clest, 1, "enemy", cut=0.30)


def _resolve(b, skill, label):
    c = b.clest
    a = c.effective_attrs()
    missing = 1 - c.now("HP") / max(1, c.most("HP"))
    got = b.heal(c, weapons.floor((a["VIT"] + a["TEN"]) * (1 + missing)), skill.name)
    _say(b, f"{label}\nClest +{got} HP", "heal")


def _fury(b, skill, label):
    c = b.clest
    cost = min(c.now("HP") - 1, max(1, weapons.floor(c.now("HP") * 0.1)))
    c.change("HP", -cost)
    b.changed(c, -cost)
    _hit(b, skill, f"{label} (-{cost} HP)")


def _shatter(b, skill, label):
    landed, _, _ = _hit(b, skill, label)
    if landed and b.enemy.alive:
        b.statuses.add("Exposed", b.enemy, 3)
        _say(b, f"{b.enemy.name}\nis Exposed!", "alert")


def _riposte(b, skill, label):
    b.statuses.add("Riposte", b.clest, 1, "enemy", eva=b.clest.effective_attrs()["DEX"])
    _say(b, f"{label}\nClest waits for an opening.", "defend")


def _stonewall(b, skill, label):
    ward = b.clest.effective_attrs()["VIT"] * 3
    b.ward = max(b.ward, ward)
    b.statuses.add("Steadfast", b.clest, 3)
    _say(b, f"{label}\nWard {b.ward:g}, can't be Stunned.", "defend")


def _status_only(name, turns, clock, text, **data):
    def handler(b, skill, label):
        b.statuses.add(name, b.clest, turns, clock, **data)
        _say(b, f"{label}\n{text}", "defend")
    return handler


def _pounce(b, skill, label):
    landed, _, _ = _hit(b, skill, label)
    owner, gap = b.speed_leader()
    if landed and owner is b.clest and b.clest.speed_threshold:
        # Pounce adds the leading gap again; the round-end speed check
        # generates the resulting extra turn after all declarations play.
        b.speed_counter += gap


def _counter(b, skill, label):
    b.statuses.add("Guarded", b.clest, 1, "enemy", cut=0.50)
    b.statuses.add("Counter", b.clest, 1, "enemy")
    _say(b, f"{label}\nGuarded, ready to strike back.", "defend")


def _second_wind(b, skill, label):
    c = b.clest
    got = b.heal(c, weapons.floor(c.most("HP") * 0.25), skill.name)
    sp = c.effective_attrs()["TEN"]
    c.change("SP", sp)
    _say(b, f"{label}\nClest +{got} HP, +{sp:g} SP", "heal")


def _rampage(b, skill, label):
    frac = b.clest.now("HP") / max(1, b.clest.most("HP"))
    _multi(b, skill, label, 4 if frac < 0.3 else 3 if frac < 0.6 else 2)


def _cataclysm(b, skill, label):
    _hit(b, skill, label, pierce=True)
    b.statuses.add("Exhausted", b.clest, 1)
    _say(b, "Clest is Exhausted.", "wait")


def _cuts(b, skill, label):
    def bleed(crit):
        if crit:
            b.statuses.add("Bleeding", b.enemy, 3, "round")
    _multi(b, skill, label, skill.hits, after=bleed)


def _fortress(b, skill, label):
    c = b.clest
    b.statuses.add("Guarded", c, 3, "enemy", cut=0.50)
    b.statuses.add("Steadfast", c, 3, "enemy")
    b.statuses.add("Fortress", c, 3, "round", heal=c.effective_attrs()["VIT"] * 0.5)
    _say(b, f"{label}\nGuarded, Steadfast and healing.", "defend")


def _last_stand(b, skill, label):
    ten = b.clest.effective_attrs()["TEN"]
    b.statuses.add("Last Stand", b.clest, 3, ten=ten)
    _say(b, f"{label}\nSkills cost no SP; BRU and DEX +{ten:g}.", "alert")


def _whirlwind(b, skill, label):
    _multi(b, skill, label, skill.hits, follow=True)


def _berserk(b, skill, label):
    b.statuses.add("Berserk", b.clest, 3)
    _say(b, f"{label}\nBRU +50%, +20% crit, DEF halved.", "alert")


HANDLERS = {
    "bash": _hit, "precise": _hit, "slam": _slam, "roar": _roar,
    "crush": lambda b, s, l: _hit(b, s, l, pierce=True),
    "flurry": lambda b, s, l: _multi(b, s, l, s.hits, streak_bonus=0.2),
    "bulwark": _status_only("Guarded", 2, "enemy", "Guarded: 40% less damage.", cut=0.40),
    "defiance": _defiance, "lunge": _hit, "guard": _guard,
    "resolve": _resolve, "fury": _fury,
    "shatter": _shatter, "riposte": _riposte, "stonewall": _stonewall,
    "unbroken": _status_only("Unbroken", 3, "own", "Clest refuses to fall."),
    "pounce": _pounce, "counter": _counter, "second_wind": _second_wind,
    "rampage": _rampage,
    "cataclysm": _cataclysm, "cuts": _cuts, "fortress": _fortress,
    "last_stand": _last_stand, "whirlwind": _whirlwind,
    "deflect": _status_only("Deflect", 1, "enemy", "Ready to turn the next blow."),
    "endure": _status_only("Endure", 3, "enemy", "Half of each hit comes from SP."),
    "berserk": _berserk,
}


def status_line(b, fighter, width=None):
    """Short text of a fighter's statuses for the battle screen: whole names
    only, as many as fit in width."""
    text = ""
    for s in b.statuses.of(fighter):
        if s.name in ("Counter",):
            continue
        n = f"{s.name} x{s.data['stacks']}" if s.name == "Bleeding" else s.name
        more = f"{text}  {n}" if text else n
        if width is not None and len(more) > width:
            break
        text = more
    return text
