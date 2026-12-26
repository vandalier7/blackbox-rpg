"""Enemy decision making, progression and combat hooks."""

from .catalog import EXPANDED_ENEMIES as ENEMIES, SPRITE_KITS
from .skills import EnemySkill, SKILLS, _state, _self, hp_frac, strike, inflict
from .spawns import SPAWNS, MINIBOSSES
from .traits import TRAITS, SCORCH_CHANCE, SCORCH

import random

import battle_skills
import combat
import weapons
from statuses import ENEMY_STATUSES as STATUSES, ENEMY_DEBUFFS, DOT_KINDS, POISON_CAP

from items.materials import DROP_ITEMS

ATTACK_WEIGHT = 3          # PLACEHOLDER: the ordinary attack's AI weight
RED, MISS_COLOR, GOOD = combat.THEIRS, combat.THEIR_MISS, combat.OURS

_orig = {}


def _modifiers(book, s):
    """Extra (mod key, fn) pairs for the new statuses, then the game's."""
    name, holder, d = s.name, s.holder.name, s.data
    mine = lambda ctx: ctx.get("who") == holder
    out = []
    if name == "Dazzled":
        out.append(("combat.hit_chance",
                    lambda v, ctx: v * 0.7 if ctx.get("attacker") == holder else v))
    elif name == "Hesitant":
        out.append(("combat.damage", lambda v, ctx: v * 0.5
                    if ctx.get("attacker") == holder and ctx.get("kind") in ("attack", "skill") else v))
    elif name == "Slowed":
        out.append(("stat.spd", lambda v, ctx: v - d.get("spd", 30) if mine(ctx) else v))
    elif name == "Sapped":
        out.append(("combat.attack_sp", lambda v, ctx: v + 1))   # only Clest attacks with SP
        out.append(("skill.sp_cost", lambda v, ctx: v + 2))
    elif name == "Weakened":
        out.append(("attr.BRU", lambda v, ctx: v * 0.8 if mine(ctx) else v))
        out.append(("attr.DEX", lambda v, ctx: v * 0.8 if mine(ctx) else v))
    elif name == "Hardened":
        out.append(("stat.defense", lambda v, ctx: v + d["def"] if mine(ctx) else v))
    elif name == "Enraged":
        out.append(("combat.damage",
                    lambda v, ctx: v * d["mul"] if ctx.get("attacker") == holder else v))
    elif name == "Evasive":
        out.append(("stat.evasion", lambda v, ctx: v * d["mul"] if mine(ctx) else v))
    elif name == "Hasted":
        out.append(("stat.spd", lambda v, ctx: v + d["spd"] if mine(ctx) else v))
    elif name == "Thorn Armor":
        def thorns(v, ctx):
            if ctx.get("defender") == holder and ctx.get("kind") in ("attack", "skill") and v > 0:
                b = book.b
                _state(b)["reflect"] += max(1, weapons.floor(v * d["frac"]))
            return v
        out.append(("combat.hp_loss", thorns))
    return out + _orig["modifiers"](book, s)


# ================================================================ enemies

class Foe(combat.Fighter):
    """An enemy whose SPD, EVA, DEF and RES go through the Mods (who = its
    name), so statuses can change them. make_enemy's numbers are the base."""

    def _stat(self, key, attr):
        base = self.__dict__.get(attr, 0)
        game = getattr(self, "game", None)
        return game.mods.apply(key, base, {"who": self.name}) if game else base

    spd = property(lambda s: s._stat("stat.spd", "spd"),
                   lambda s, v: s.__dict__.__setitem__("spd", v))
    evasion = property(lambda s: s._stat("stat.evasion", "evasion"),
                       lambda s, v: s.__dict__.__setitem__("evasion", v))
    defense = property(lambda s: s._stat("stat.defense", "defense"),
                       lambda s, v: s.__dict__.__setitem__("defense", v))
    resistance = property(lambda s: s._stat("stat.resistance", "resistance"),
                          lambda s, v: s.__dict__.__setitem__("resistance", v))


# ================================================================ battle hooks

def _kit(enemy):
    return getattr(enemy, "kit", None) or ENEMIES.get(enemy.name, {}).get("kit") \
        or combat.ENEMIES.get(enemy.name, {}).get("kit")


def usable(b, key):
    """Can the enemy use this skill on this turn?"""
    e, st, skill = b.enemy, _state(b), SKILLS[key]
    if e.now("SP") < skill.sp or st["ready"].get(key, 0) > st["turn"]:
        return False
    if skill.once and key in st["used"]:
        return False
    return skill.when is None or bool(skill.when(b, e))


def choose(b):
    """A skill key, or None for the game's ordinary attack/rest."""
    kit = [k for k in (_kit(b.enemy) or ()) if usable(b, k)]
    if not kit:
        return None
    rng = b.rng if hasattr(b.rng, "choices") else random
    keys = kit + [None]
    weights = [SKILLS[k].weight for k in kit] + [ATTACK_WEIGHT]
    return rng.choices(keys, weights=weights)[0]


def use(b, key):
    e, st, skill = b.enemy, _state(b), SKILLS[key]
    e.change("SP", -skill.sp)
    st["ready"][key] = st["turn"] + skill.cooldown + 1
    if skill.once:
        st["used"].add(key)
    skill.do(b, skill)


def enemy_turn(self):
    if not _kit(self.enemy):
        return _orig["enemy_turn"](self)
    st = _state(self)
    st["turn"] += 1
    key = choose(self)
    if key is None:
        target = _orig["enemy_turn"](self)
        if target is self.clest and self.clest.alive and \
                "scorching" in ENEMIES.get(self.enemy.name, {}).get("traits", ()) and \
                self.rng.random() < SCORCH_CHANCE:
            inflict(self, "Burning", self.clest, SCORCH[1], "round", dmg=SCORCH[0])
        return target
    use(self, key)
    return None


def play_turn(self, fighter, choose=None):
    ran = _orig["play_turn"](self, fighter, choose)
    st = getattr(self, "_foe", None)
    if st and st["reflect"] and self.clest.alive:
        n, st["reflect"] = st["reflect"], 0
        self.clest.change("HP", -n)
        self.changed(self.clest, -n)
        self.say(f"Thorn Armor\nClest -{n} HP", "attack", RED)
    return ran


def end_round(self):
    """Burning and Poisoned hurt before the round's statuses tick (fixed
    damage like Bleeding: no DEF/RES, Ward still absorbs it)."""
    for s in list(self.statuses.active):
        if s.name in DOT_KINDS and s.holder.alive and self.result is None:
            per = s.data.get("dmg", 3) * s.data.get("stacks", 1)
            dmg = self.damage(self.enemy, s.holder, per, kind="bleed")
            tick = getattr(getattr(self, "fx", None), "on_status_tick", None)
            if dmg and tick:
                tick(s.holder, s.name)
            self.say(f"{s.name}\n{s.holder.name} -{dmg} HP", "attack", RED)
    return _orig["end_round"](self)


def run_away(self):
    if self.statuses.has(self.clest, "Rooted"):
        self.say("Rooted!\nClest can't get away.", "run", combat.OUR_MISS)
        return False
    return _orig["run_away"](self)


# From the Looming Forest on (every area with a level band) enemies are
# tougher: HP and ATK multiplied by these, and the base game's sprites get
# skills (in the Lush Expanse, the tutorial, they stay as they were).
# band's lowest level -> (HP x, ATK x); levels between are interpolated.
# Tuned with a party "of the area" (Pine one over the band's lowest, shop
# gear for that tier): ~85% wins with Clest's points spent by a build,
# ~60% with them left unspent. Bands 2 and 4 eased after the owner's
# 100-bot run (Looming Forest 52-68% against its new enemies, most bots
# still on the old Dagger). Starred bosses keep balance.py's own tuning.
BAND_SCALE = {2: (1.0, 1.0), 4: (1.0, 1.0), 6: (1.0, 1.0), 8: (1.0, 1.0),
              9: (1.0, 1.0), 10: (1.0, 1.0)}


def band_scale(lo):
    keys = sorted(BAND_SCALE)
    if lo <= keys[0]:
        return BAND_SCALE[keys[0]]
    if lo >= keys[-1]:
        return BAND_SCALE[keys[-1]]
    for a, b in zip(keys, keys[1:]):
        if a <= lo <= b:
            k = (lo - a) / (b - a)
            return tuple(x + (y - x) * k for x, y in zip(BAND_SCALE[a], BAND_SCALE[b]))


# Each level above an enemy's lowest adds this much on top of the base
# game's +2 ATK and +6 HP (so +4 ATK, +12 HP a level in the test build),
# in every area but the Lush Expanse.
LEVEL_ATK, LEVEL_HP = 2, 6


def make_enemy(name, rng, levels=None):
    lo, hi = combat.ENEMIES[name]["level"]
    band = levels
    if levels and not combat.ENEMIES[name].get("starred"):
        # in a banded area every enemy matches the band: it rolls anywhere
        # in it (not its own range squeezed onto the band's edge)
        level = rng.randint(*levels)
        levels = (level, level)
    f = _orig["make_enemy"](name, rng, levels)
    # only in areas with a level band: the Lush Expanse (the tutorial) has
    # none and keeps the base game's growth
    bonus = max(0, f.level - lo) if levels else 0
    if bonus:
        f.atk += bonus * LEVEL_ATK
        hp = f.stats["HP"]
        hp[0] += bonus * LEVEL_HP
        hp[1] += bonus * LEVEL_HP
    if levels and not combat.ENEMIES[name].get("starred"):
        hp_x, atk_x = band_scale(levels[0] if not band else band[0])
        f.atk = round(f.atk * atk_x)
        hp = f.stats["HP"]
        hp[0] = hp[1] = round(hp[1] * hp_x)
        if name in SPRITE_KITS:
            f.kit = list(SPRITE_KITS[name])
    if name in ENEMIES:
        f.__class__ = Foe
    return f


def _bind_game(battle_init):
    def init(self, game, enemy, can_run=True):
        battle_init(self, game, enemy, can_run)
        if isinstance(enemy, Foe):
            enemy.game = game
    return init


def _place_minibosses(world_get):
    """World.get: when a miniboss's area is built (or a saved one is first
    reached), place its star once, in a patch of the kind it prefers if
    there is one. spawn_star never replaces an existing or defeated one."""
    def get(self, name):
        area = world_get(self, name)
        done = self.__dict__.setdefault("_test_stars", set())
        if name not in done:
            done.add(name)
            for boss, (home, kinds) in MINIBOSSES.items():
                if home == name and boss in combat.ENEMIES:
                    rng = random.Random(f"{self.seed}:{boss}")
                    if not area.spawn_star(boss, rng, kinds):
                        area.spawn_star(boss, rng)
        return area
    return get


_installed = False


def install(game_module=None):
    """Hook everything in (once). game_module: the module whose ITEMS get
    the drop materials (testing.py passes itself)."""
    global _installed
    if game_module is not None:
        items = getattr(game_module, "ITEMS", None)
        if items is not None:
            for k, v in DROP_ITEMS.items():
                items.setdefault(k, v)
    if _installed:
        return
    _installed = True
    for name, e in ENEMIES.items():
        combat.ENEMIES.setdefault(name, e)
    _orig.update(
        enemy_turn=combat.Battle.enemy_turn, end_round=combat.Battle.end_round,
        run_away=combat.Battle.run_away, play_turn=combat.Battle.play_turn,
        make_enemy=combat.make_enemy, modifiers=battle_skills._modifiers)
    combat.Battle.enemy_turn = enemy_turn
    combat.Battle.end_round = end_round
    combat.Battle.run_away = run_away
    combat.Battle.play_turn = play_turn
    combat.Battle.__init__ = _bind_game(combat.Battle.__init__)
    combat.make_enemy = make_enemy
    battle_skills._modifiers = _modifiers
    import worldmap
    worldmap.World.get = _place_minibosses(worldmap.World.get)
    battle_skills.DEBUFFS = tuple(battle_skills.DEBUFFS) + ENEMY_DEBUFFS


def bestiary():
    """Plain-text list of the new enemies and their skills (for reading)."""
    out = []
    for name, e in ENEMIES.items():
        star = " (MINIBOSS)" if e.get("starred") else ""
        out.append(f"{name}{star}  Lv {e['level'][0]}-{e['level'][1]}  {e['area']}")
        out.append(f"  HP {e['hp']}  ATK {e['atk']}  DEF {e['defense']}  RES {e['resistance']:g}%"
                   f"  SPD {e['spd']}  ACC {e['accuracy']}  EVA {e['evasion']}  SP {e['sp']}")
        for k in e["kit"]:
            s = SKILLS[k]
            out.append(f"  - {s.name} ({s.sp} SP, cd {s.cooldown}): {s.desc}")
        for t in e["traits"]:
            out.append(f"  * {t}: {TRAITS[t]}")
    return "\n".join(out)
