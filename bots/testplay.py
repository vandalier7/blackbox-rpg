"""
bots/testplay.py - balance bots for the TEST BUILD (testing.py + testcontent/).

Imports testing first, so `import game` in playtest.py returns the test
build, then reuses playtest.py's headless fight loop.

Run from the rpg folder:
    python bots/testplay.py ladder  [--fights 300] [--json out.json]
    python bots/testplay.py journey [--bots 5] [--days 60] [--json out.json]
    python bots/testplay.py openings [--bots 4] [--days 90]   (each New Game weapon x 3 builds)
    python bots/testplay.py all

ladder   every enemy, in every area it spawns in, at that area's level
         range, against a party "of that area" (Pine level = the area's
         lowest enemy level, Clest's points spent by build, shop gear for
         that tier). Win %, rounds, HP lost. Minibosses included.
journey  bots walk the new areas in order (Lush -> Saltwind -> Hollowroot
         -> Sunken Fen -> Windworn -> Ember Ridge -> Cinder Caldera),
         hunting what spawns there, feeding Pine at the free wild Lotus in
         the Lush Expanse on every trip to The City, buying gear.
         They move on once they win >= 85% of their last 20 fights there.
         Simplifications: trips to The City take a flat 4 hours (no walking
         between areas), no camps, cooking or battle items, only Wren's side
         quest; minibosses are fought once per area when the bot moves on.
         Clest learns skills with Pine's level-ups (SKILL_ORDER per build,
         random for Careless), equips the best ones for her weapon, and
         uses them in fights (pick_skill).
         The "fatten up" plan (readme/21): on every city trip the bot crafts
         before Pine eats (workshop): bags, camp gear, banes, armor, runes
         (learned at once, skills/spells/passives), heals, MP drinks, oils,
         throwables and Smudge Sticks; spends left-over Skill Points on the
         Passive Web; lights a Smudge Stick before resting; Pine throws
         Bitter Dust / casts Sap and Snare at bosses (pine_orders).
"""
import argparse, collections, json, os, random, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import testing  # noqa: E402,F401  (must come before playtest's `import game`)
import runpy    # noqa: E402
import active_skills  # noqa: E402
from testcontent import fatten as FAT
from testcontent import squads as SQ  # noqa: E402  (the "fatten up" plan)

PT = runpy.run_path(os.path.join(HERE, "playtest.py"), run_name="playtest")
G, combat, lotus, city, rules, weapons, armor = (
    PT["G"], PT["combat"], PT["lotus"], PT["city"], PT["rules"],
    PT["weapons"], PT["armor"])
fight, new_game, full_heal = PT["fight"], PT["new_game"], PT["full_heal"]

# in level order (the bands rise with distance from the Looming Forest)
ROUTE = ["Lush Expanse", "Looming Forest", "Mucky Swamp", "Charred Hillside",
         "Hollowroot Weald", "Saltwind Coast", "Sunken Fen", "Ember Ridge",
         "Briar Pass", "Cinder Caldera", "Windworn Highlands"]
MINIBOSS = {"Saltwind Coast": "Saltwind Hermit", "Hollowroot Weald": "Old Bramblehide",
            "Sunken Fen": "Mire Queen", "Windworn Highlands": "Windworn Roc",
            "Ember Ridge": "Cinder Matron", "Cinder Caldera": "Caldera Drake"}
PRICES = {r[0]: r[1] for tabs in city.STOCK["weaponsmith"].values() for r in tabs}
PRICES.update({n: a.price for n, a in armor.ARMOR.items()})

# party "of an area": weapon + armor by tier (what the shop sells)
BUILDS = {
    "Balanced": {"attrs": {"BRU": 1, "DEX": 1, "VIT": 1},
                 "weapons": ["Sword", "Bog Iron Sword", "Thornbrand"]},
    "Brute":    {"attrs": {"BRU": 3},
                 "weapons": ["Axe", "Ironbark Maul", "Ember Hatchet"]},
    "Duelist":  {"attrs": {"DEX": 3},
                 "weapons": ["Dual Blades", "Obsidian Fang", "Dewsilk Twins"]},
    "Tank":     {"attrs": {"VIT": 2, "TEN": 1},
                 "weapons": ["Hammer", "Ironbark Maul", "Golemfist"]},
    "Lancer":   {"attrs": {"DEX": 2, "BRU": 1},
                 "weapons": ["Spear", "Reed Pike", "Heartwood Longbow"]},
}
ARMOR_TIERS = [["Leather Cap", "Leather Vest", "Leather Leggings", "Leather Boots"],
               ["Chain Coif", "Chainmail", "Chain Leggings", "Leather Boots"],
               ["Iron Helm", "Iron Breastplate", "Iron Greaves", "Iron Sabatons"]]


# ---- fight measurements (balance research, 2026-12-19): gross damage the
# enemy deals Clest, and its biggest single turn, recorded on the Battle.
_orig_damage = combat.Battle.damage
_orig_play_turn = combat.Battle.play_turn


def _damage(self, attacker, defender, base, *a, **k):
    dmg = _orig_damage(self, attacker, defender, base, *a, **k)
    if attacker is self.enemy and defender is self.clest:
        self.bot_taken = getattr(self, "bot_taken", 0) + (dmg or 0)
        self.bot_turn = getattr(self, "bot_turn", 0) + (dmg or 0)
    return dmg


def _play_turn(self, fighter, *a, **k):
    self.bot_turn = 0
    try:
        return _orig_play_turn(self, fighter, *a, **k)
    finally:
        self.bot_worst = max(getattr(self, "bot_worst", 0), self.bot_turn)
        self.bot_turn = 0


combat.Battle.damage = _damage
combat.Battle.play_turn = _play_turn


# Skills each build learns, in order (skipped while not learnable yet:
# the web needs a neighbor closer to the roots first). Careless learns at
# random. Loadout: the build's first skill, then the highest-ring ones
# its weapon can use.
SKILL_ORDER = {
    "Balanced": ["precise", "bash", "lunge", "pounce", "guard", "whirlwind",
                 "resolve", "second_wind"],
    "Brute":    ["bash", "crush", "fury", "shatter", "rampage", "cataclysm",
                 "roar", "berserk"],
    "Duelist":  ["precise", "flurry", "riposte", "cuts", "lunge", "pounce",
                 "guard", "counter"],
    "Tank":     ["slam", "bash", "bulwark", "resolve", "stonewall", "crush",
                 "second_wind", "fortress"],
    "Lancer":   ["precise", "lunge", "pounce", "bash", "whirlwind", "guard",
                 "counter", "crush"],
}
HEALS = {"second_wind", "resolve", "last_stand"}
GUARDS = {"bulwark", "stonewall", "fortress", "unbroken", "endure", "deflect",
          "defiance", "riposte", "counter",
          # rune skills (fatten plan)
          "r_stone_skin", "r_barkhide", "r_brace", "r_thorn_coat", "r_cinder_guard",
          "r_scale_ward", "r_gale_step"}
BUFFS = {"roar", "berserk", "r_hunters_mark", "r_flame_edge", "r_hawk_eye"}
SP_SKILLS = {"r_second_breath"}

# Passive Web picks per build (Careless: at random)
PASSIVE_ORDER = {
    "Balanced": ["p_heavy_hands", "p_thick_skin", "p_steady_aim", "p_deep_breath",
                 "p_second_skin", "p_opportunist", "p_light_feet", "p_bloodlust"],
    "Brute":    ["p_heavy_hands", "p_bonebreaker", "p_grit", "p_bloodlust",
                 "p_overpower", "p_deep_breath", "p_thick_skin"],
    "Duelist":  ["p_steady_aim", "p_keen_edge", "p_opportunist", "p_light_feet",
                 "p_flow", "p_heavy_hands"],
    "Tank":     ["p_thick_skin", "p_second_skin", "p_iron_will", "p_deep_breath",
                 "p_warm_blood", "p_last_light", "p_grit"],
    "Lancer":   ["p_steady_aim", "p_heavy_hands", "p_keen_edge", "p_opportunist",
                 "p_bonebreaker", "p_flow"],
}
# what the bots keep in stock (per personality: heals, MP drinks)
STOCK = {"Cautious": (10, 4), "Grinder": (8, 3), "Steady": (6, 3), "Thrifty": (4, 2),
         "Reckless": (3, 1), "Careless": (3, 1)}
KEEP_CLASSES = ("Consumable", "Tool", "Rune", "Bag")     # the bot never sells these


def learn_skills(g, order, rng=None):
    """Spend Clest's skill points on the web, in `order` (rng: at random)."""
    import skillweb
    while g.clest.skill_points >= skillweb.LEARN_COST:
        tree = skillweb.game_tree(g.clest)
        keys = [k for k in (order or []) if not tree.why_not_learn(k)]
        if rng is not None:
            keys = [k for k in skillweb.DEMO_NODES if not tree.why_not_learn(k)]
            rng.shuffle(keys)
        if not keys:
            return
        g.clest.active_skills.add(keys[0])


def equip_skills(g, order):
    """Fill Clest's slots with learned skills her weapon can use."""
    import active_skills
    cls = g.clest.weapon.cls
    S = active_skills.SKILLS
    learned = [k for k in order if k in g.clest.active_skills] + \
        sorted(g.clest.active_skills - set(order))
    usable = [k for k in learned if S[k].usable_with(cls)]
    # the build's first skill stays (its signature), then the highest rings
    first = usable[:1] if usable and usable[0] == order[0] else []
    # rune skills (ring 0) rank like ring 2.5
    rest = sorted((k for k in usable if k not in first), key=lambda k: -(S[k].ring or 2.5))
    g.clest.loadout = (first + rest)[:g.clest.skill_slots()]


def pick_skill(b, careful=0.45, reserve=True, used=None):
    """The skill a bot uses this turn, or None to attack. Heals when hurt,
    guards when hurt (careful = HP fraction), buffs early, Body Slam when
    ready, else the hardest-hitting damage skill, keeping SP for a few
    plain attacks (reserve)."""
    import active_skills, battle_skills
    c, e = b.clest, b.enemy
    hp = c.now("HP") / max(1, c.most("HP"))
    foe = e.now("HP") / max(1, e.most("HP"))
    ready = [k for k in c.equipped() if b.skill_problem(k) is None]
    keep = b.attack_cost() * 3 if reserve else 0
    best, best_score = None, 0.0
    for k in ready:
        s = active_skills.SKILLS[k]
        if k in HEALS:
            score = 1000 if hp < 0.5 else 0
        elif k in GUARDS:
            score = 500 if hp < careful and foe > 0.25 else 0
        elif k == "roar":
            score = 400 if hp < 0.6 else 0
        elif k == "berserk":
            score = 300 if foe > 0.5 and hp > 0.5 else 0
        elif k == "slam":
            score = 350 if foe > 0.2 else 0
        elif k in BUFFS:
            score = 300 if foe > 0.5 else 0
        elif k in SP_SKILLS:
            score = 600 if c.now("SP") < c.most("SP") * 0.3 else 0
        elif s.power is None:
            score = 0
        else:
            if c.now("SP") - battle_skills.sp_cost(b, s) < keep:
                continue
            if k == "fury" and hp < 0.5:
                continue
            if k == "cataclysm" and foe < 0.3:
                continue
            score = battle_skills.power(b, s) * s.hits * (1 + s.crit / 200)
        if score > best_score:
            best, best_score = k, score
    if best and used is not None:
        used[best] += 1
    return best


def pine_orders(b):
    """Bot boss policy: declare a debuff or return None for ordinary support."""
    if not combat.ENEMIES.get(b.enemy.name, {}).get("starred"):
        return None
    bag, p, e = b.game.bag, b.pine, b.enemy
    if not b.statuses.has(e, "Blunted"):
        if "Sap" in p.equipped_spells() and p.now("MP") >= combat.SPELLS["Sap"]["mp"]:
            return ("spell", "Sap", e)
        if bag.count("Bitter Dust"):
            return ("item", "Bitter Dust", e)
    if not b.statuses.has(e, "Slowed"):
        if "Snare" in p.equipped_spells() and p.now("MP") >= combat.SPELLS["Snare"]["mp"]:
            return ("spell", "Snare", e)
        if bag.count("Sap Snare"):
            return ("item", "Sap Snare", e)
    return None


def set_level(g, level):
    """Pine at `level` exactly as the Lotus would leave him."""
    while g.pine.level < level:
        g.pine.level += 1
        g.clest.gain_points()
        for stat, n in lotus.LEVEL_GAIN.items():
            if stat in g.pine.stats:
                g.pine.stats[stat][0] += n
                g.pine.stats[stat][1] += n


def spend(g, weights):
    order = [a for a, w in weights.items() for _ in range(w)]
    i = 0
    while g.clest.points > 0:
        g.clest.add_point(order[i % len(order)])
        i += 1


def party(seed, build, level, tier):
    b = BUILDS[build]
    g = new_game(seed, b["weapons"][tier], gear=ARMOR_TIERS[tier])
    set_level(g, level)
    spend(g, b["attrs"])
    g.clest.refresh(fill=True)
    full_heal(g)
    return g


def tier_for(level):
    return 0 if level <= 4 else 1 if level <= 7 else 2


def spawns():
    """area -> {enemy: patches it spawns in} (one generated world)."""
    g = G.Game(seed=1)
    out = {}
    for a in ROUTE + ["Looming Forest", "Mucky Swamp", "Charred Hillside"]:
        if a not in g.world.rules:
            continue
        ar = g.world.get(a)
        c = collections.Counter()
        for x, y in ar.cells():
            for e in ar.patch(x, y).enemies:
                c[e] += 1
        out[a] = dict(c)
    for a, boss in MINIBOSS.items():
        out.setdefault(a, {})[boss] = 0
    return out


def ladder(fights=300, seed=7, builds=("Balanced", "Brute", "Duelist")):
    rows = []
    for area, enemies in spawns().items():
        levels = G.AREA_LEVELS.get(area)
        plevel = levels[0] if levels else 1
        for enemy in enemies:
            for build in builds:
                g = party(seed, build, plevel, tier_for(plevel))
                g.rng = random.Random(f"{seed}:{area}:{enemy}:{build}")
                res = []
                for _ in range(fights):
                    full_heal(g)
                    if "Ward" not in g.pine.spells and combat.ENEMIES[enemy].get("starred"):
                        g.pine.spells.append("Ward")
                        g.pine.equip_spell("Ward")
                    e = combat.make_enemy(enemy, g.rng, levels)
                    r = fight(g, e, can_run=False)
                    r.pop("battle")
                    res.append(r)
                rows.append({
                    "area": area, "enemy": enemy, "build": build,
                    "pine_level": plevel, "weapon": g.equipment["Clest"]["Weapon"],
                    "boss": bool(combat.ENEMIES[enemy].get("starred")),
                    "enemy_level": statistics.mean(r["enemy_level"] for r in res),
                    "win": sum(r["result"] == "win" for r in res) / fights,
                    "rounds": statistics.mean(r["rounds"] for r in res),
                    "clest_hp_lost": statistics.mean(r["clest_hp_lost"] for r in res),
                    "pine_hp_lost": statistics.mean(r["pine_hp_lost"] for r in res),
                    "clest_hp": g.clest.most("HP"), "pine_hp": g.pine.most("HP"),
                    "pine_ko": sum(r["result"] == "lose" and not g.pine.alive for r in res) / fights,
                })
    return rows


def print_ladder(rows):
    print("\n== Ladder: party of the area (Pine lv = area's lowest level). win% / rounds / Clest HP lost of max")
    key = lambda r: (r["area"], r["enemy"])
    by = collections.defaultdict(list)
    for r in rows:
        by[key(r)].append(r)
    for (area, enemy), rs in by.items():
        r0 = rs[0]
        cells = "  ".join(f"{r['build'][:4]} {r['win']*100:4.0f}% {r['rounds']:4.1f}r "
                          f"{r['clest_hp_lost']:3.0f}/{r['clest_hp']:.0f}" for r in rs)
        star = "*" if r0["boss"] else " "
        print(f"{area[:16]:16} P{r0['pine_level']:<2} {star}{enemy[:17]:17} lv{r0['enemy_level']:4.1f}  {cells}")


# ------------------------------------------------------------------ journey

# How each bot plays (on top of its build). rest: rest when Clest's HP is
# under this share (Pine at rest - 0.1); run: flee below this HP share;
# move_on: (fights in the area, share of the last 20 won) before leaving;
# city: days between trips; shop: "weapon" first, "armor" first, or "save"
# (nothing but the next weapon); points: "build" or "random".
PERSONALITIES = {
    "Steady":   dict(rest=0.6, run=0.25, move_on=(30, 0.85), city=2.0, shop="weapon", points="build"),
    "Cautious": dict(rest=0.8, run=0.45, move_on=(40, 0.92), city=1.5, shop="armor", points="build"),
    "Reckless": dict(rest=0.35, run=0.0, move_on=(20, 0.75), city=3.0, shop="weapon", points="build"),
    "Grinder":  dict(rest=0.6, run=0.25, move_on=(50, 0.95), city=2.0, shop="armor", points="build"),
    "Thrifty":  dict(rest=0.6, run=0.25, move_on=(30, 0.85), city=2.5, shop="save", points="build"),
    "Careless": dict(rest=0.5, run=0.2, move_on=(25, 0.8), city=2.0, shop="weapon", points="random"),
}
# a boss that must be beaten before leaving an area (gate quests)
GATES = {"Lush Expanse": "Bandit Chief"}


class Journey:
    CITY_MINUTES = 240

    def __init__(self, build, seed, days, start="Dagger", personality="Steady"):
        self.build, self.seed, self.days = build, seed, days
        self.personality = personality
        self.p = PERSONALITIES[personality]
        self.gate_tries = collections.Counter()
        self.g = g = new_game(seed, start)
        g.equipment["Clest"]["Weapon"] = start
        self.rng = random.Random(f"j:{seed}")
        self.c = collections.Counter()
        self.c["bought_" + start] = 1
        self.recent = collections.deque(maxlen=20)
        self.area_i = 0
        self.arrive = {ROUTE[0]: 0.0}
        self.area_stats = collections.defaultdict(collections.Counter)
        self.enemy_stats = collections.defaultdict(lambda: [0, 0, 0])  # win, lose, ran
        # (area, enemy) -> Counter of (enemy level, Pine level, result)
        self.levels = collections.defaultdict(collections.Counter)
        self.bosses = {}
        self.timeline = []
        self.last_city = 0.0
        self.copper_in = collections.Counter()
        self.copper_out = collections.Counter()
        self.skill_uses = collections.Counter()
        self.made = collections.Counter()
        self.metrics = collections.defaultdict(collections.Counter)
        self.copper_area = collections.Counter()
        g.copper += lotus.SILVER          # quest 3 loan, as playtest does
        g.debts["Merchandise Trader"] = lotus.SILVER

    @property
    def day(self):
        return self.g.clock.now() / 86400

    @property
    def area(self):
        return ROUTE[self.area_i]

    def note(self, t):
        self.timeline.append((round(self.day, 1), t))

    def spend(self, m, what):
        self.g.spend(m)
        self.area_stats[self.area]["min_" + what] += m

    def battle(self, name, can_run=True):
        g = self.g
        levels = G.AREA_LEVELS.get(self.area)
        names = SQ.pick_pack(g, name, levels)          # 1-3 enemies (squads.py)
        enemy = SQ.make_pack(g, names, levels) if len(names) > 1 else \
            combat.make_enemy(name, g.rng, levels)
        group = enemy if isinstance(enemy, list) else [enemy]
        for n in names:
            g.met.add(n)
        self.c[f"pack_{len(names)}"] += 1
        if combat.ENEMIES[name].get("starred") and "Ward" not in g.pine.spells:
            g.pine.spells.append("Ward")
            g.pine.equip_spell("Ward")
        pine_level = g.pine.level
        equip_skills(g, SKILL_ORDER[self.build])
        reckless = self.personality in ("Reckless", "Careless")
        careful = 0.6 if self.personality == "Cautious" else 0.0 if self.personality == "Reckless" else 0.45
        used = self.skill_uses
        def skill(b):
            alive = [e for e in b.enemies if e.alive]
            if len(alive) > 1:                          # finish off the weakest first
                b.target = min(alive, key=lambda e: e.now("HP"))
            return pick_skill(b, careful, not reckless, used)
        r = fight(g, enemy, {"run_below": self.p["run"], "skill": skill, "pine": pine_orders}, can_run=can_run)
        b = r.pop("battle")
        hp = max(1, g.clest.most("HP"))
        m = self.metrics[(self.area, name)]
        m["fights"] += 1
        m["rounds"] += r["rounds"]
        m["worst_pct"] = max(m["worst_pct"], getattr(b, "bot_worst", 0) / hp * 100)
        m["worst_sum"] += getattr(b, "bot_worst", 0) / hp * 100
        if r["result"] == "win" and r["rounds"]:
            per_round = getattr(b, "bot_taken", 0) / r["rounds"]
            # rounds the enemy would need to kill Clest from full, over the
            # rounds Clest took to kill it (target: about 2 or more)
            m["ratio_sum"] += min(20.0, hp / per_round / r["rounds"]) if per_round else 20.0
            m["ratio_n"] += 1
        self.levels[(self.area, name)][(group[0].level, pine_level, r["result"])] += 1
        st = self.area_stats[self.area]
        st["fights"] += 1
        es = self.enemy_stats[(self.area, name)]
        if r["result"] == "win":
            es[0] += 1
            st["wins"] += 1
            for n in names:
                self.side_quests(n)
            b.roll_drops()                              # each enemy rolls its own
            for n, drops in b.rolled:
                g.register_victory(n, drops)
                for item, k in drops.items():
                    self.c["loot_" + item] += k
        elif r["result"] == "lose":
            es[1] += 1
            st["defeats"] += 1
            st["pine_ko" if not g.pine.alive else "clest_ko"] += 1
            m = g.recover_defeat()
            st["min_defeat"] += m
            self.note(f"lost to {name} lv{group[0].level} in {self.area}")
            self.city()
        else:
            es[2] += 1
            st["ran"] += 1
        self.recent.append(r["result"] == "win")
        return r["result"]

    def side_quests(self, enemy):
        """Side quests the bots do along the way: Wren's (4 Bark Sprites
        in the Looming Forest) pays 40 copper, Ironbark and a weapon for
        Clest's highest attribute, which the bot uses if it's better."""
        if self.area != "Looming Forest" or enemy != "Bark Sprite" or self.c["wren_done"]:
            return
        self.c["wren_kills"] += 1
        if self.c["wren_kills"] < 4:
            return
        self.c["wren_done"] = 1
        g = self.g
        g.copper += 40
        self.copper_in["quests"] += 40
        self.copper_area[self.area] += 40
        from testcontent import sidequests as SQ
        weapon = SQ.stat_weapon(g)
        cur = g.equipment["Clest"].get("Weapon")
        if PRICES.get(weapon, 0) > PRICES.get(cur, 0):
            g.equipment["Clest"]["Weapon"] = weapon
            g.clest.refresh()
        self.c["bought_" + weapon] = 1
        self.reward_weapon = weapon
        self.note(f"Wren's quest: {weapon} (had {cur})")

    def patches(self):
        a = self.g.world.area
        for x, y in a.cells():
            p = a.patch(x, y)
            if p.kind != "void" and p.enemies:
                yield (x, y), p

    def hunt(self):
        g = self.g
        if g.world.area.name != self.area:      # back from the city or a defeat
            g.world.area = g.world.get(self.area)
            g.world.x, g.world.y = g.world.area.cells()[0]
        spots = list(self.patches())
        xy, patch = self.rng.choice(spots)
        g.world.x, g.world.y = xy
        self.spend(G.COST["travel"] * 2, "travel")
        patch = g.world.here
        rules.regrow(patch, g.clock.now(), g.mods)
        explore = patch.explored < 1.0 and self.rng.random() < 0.35
        ctx = dict(g.context(), activity="explore" if explore else "hunt",
                   target=None, enemies=list(patch.enemies))
        total = rules.explore_time(patch, g.mods, g.rng, ctx)
        hits = rules.encounter_points(patch, total, g.mods, g.rng, ctx)
        done = 0
        for t, enemy in hits + [(total, None)]:
            self.spend(t - done, "explore" if explore else "hunt")
            if explore:
                got = rules.explore_finds(patch, t - done, lambda i: G.ITEMS[i][1],
                                          g.mods, g.rng, ctx, noticed=set())
                for item, n in got.items():
                    self.c["found_" + item] += g.acquire(item, n, source="found")
            done = t
            if enemy is None:
                break
            if self.battle(enemy) == "lose":
                return
            if g.clest.now("HP") < g.clest.most("HP") * 0.5:
                break
        if explore:
            patch.explored = min(1.0, patch.explored + rules.explore_gain(
                patch, g.mods, g.rng, ctx) * (done / max(1, total)))

    def rest(self):
        g = self.g
        if g.bag.count("Smudge Stick") and FAT._fat(g)["smudge"] >= 1.0:
            FAT.light(g, "Smudge Stick")
            self.made["lit_Smudge Stick"] += 1
        m = g.rng.randint(*g.REST_HOURS) * 60
        hit = rules.rest_ambush(g.world.here, m, g.mods, g.rng,
                                dict(g.context(), start_time=g.clock.now()))
        g.resting = True
        self.spend(hit[0] if hit else m, "rest")
        g.resting = False
        g.rest_gain = {}
        FAT._fat(g)["smudge"] = 1.0
        if hit:
            self.battle(hit[1], can_run=False)

    def sell(self, item, n):
        g = self.g
        rarity = G.ITEMS[item][1].lower()
        if rarity == "trash":
            return 0
        price = city.SELL_ITEM.get(item, city.SELL.get(rarity, 0)) * \
            city.SELL_CLASS.get(G.ITEMS[item][0], 1)
        got = 0
        for _ in range(n):
            if g.sell_to_trader(item, price):
                got += price
        self.copper_in["sales"] += got
        self.copper_area[self.area] += got
        return got

    def city(self):
        g = self.g
        self.last_city = self.day
        self.spend(self.CITY_MINUTES, "city")
        self.area_stats[self.area]["city_trips"] += 1
        s = lotus.state(g)
        self.workshop()
        xp_left = lambda i: lotus.xp_for(g, i, G.ITEMS[i][1], s["consumed"].get(i, 0))
        edible = [i for i in g.bag.items if lotus.consumable(i) and xp_left(i) > 0]
        # Pine eats at the wild Lotus in the Lush Expanse (claimed, free),
        # which every trip to The City passes.
        for item in edible:
            while g.bag.count(item) and xp_left(item) > 0:
                xp, lv = lotus.consume(g, item, G.ITEMS[item][1])
                g.bag.take(item)
                self.c["xp_" + self.area] += xp
                if lv:
                    self.note(f"Pine lv{g.pine.level}")
        if self.p["points"] == "random":
            while g.clest.points > 0:
                g.clest.add_point(self.rng.choice(["BRU", "DEX", "VIT", "TEN"]))
        else:
            spend(g, BUILDS[self.build]["attrs"])
        before = set(g.clest.active_skills)
        learn_skills(g, SKILL_ORDER[self.build],
                     self.rng if self.p["points"] == "random" else None)
        for k in sorted(g.clest.active_skills - before):
            self.note(f"learned {k}")
        self.learn_passives()
        self.workshop()             # new levels may allow more (runes, slots)
        for item, n in list(g.bag.items.items()):
            if G.ITEMS[item][0] in ("Quest",) + KEEP_CLASSES:
                continue
            if not self.sell(item, n) and G.ITEMS[item][1] == "Trash":
                g.bag.take(item, n)
        # still full (Lotus unaffordable, so the bot hoards XP food):
        # sell XP food too, cheapest XP first, then drop Trash
        for item in sorted(g.bag.items, key=lambda i: xp_left(i) if lotus.consumable(i) else 0):
            if g.bag.free_slots >= 3:
                break
            if G.ITEMS[item][0] not in ("Quest",) + KEEP_CLASSES:
                n = g.bag.count(item)
                if not self.sell(item, n):
                    g.bag.take(item, n)
                self.c["sold_xp_food"] += 1
        self.shop()
        g.resting = True
        self.spend(8 * 60, "rest")     # sleep at the Inn
        g.resting = False
        g.rest_gain = {}

    def craft(self, item, n=1):
        g = self.g
        if g.can_craft(item) < n or g.bag.room_for(item) < 1:
            return 0
        got = g.craft(item, n)
        if got:
            self.made[item] += got
        return got

    def workshop(self):
        """Craft before Pine eats the materials (fatten plan)."""
        g = self.g
        g.crafting_unlocked = lambda: True       # bots skip the story
        g.discover_recipes(notify=False)
        known = g.known_recipes
        heals, drinks = STOCK[self.personality]
        # bags first: more room for everything else
        for name in sorted(FAT.BAGS, key=lambda n: -FAT.BAGS[n][2]):
            worn = FAT.bags_on(g)
            if name in known and name not in worn and len(worn) < FAT.MAX_BAGS:
                if self.craft(name) and FAT.equip_bag(g, name):
                    self.note(f"carries a {name}")
        # camp gear, banes for this area, crafted armor if better
        for name in list(FAT.CAMP_GEAR) + list(FAT.BANES):
            if name in known and not g.bag.count(name):
                if name in FAT.BANES and not (FAT.BANES[name][2] & set(self.area_enemies())):
                    continue
                self.craft(name)
        for name in FAT.ARMOR_RECIPES:
            piece = armor.ARMOR[name]
            have = g.equipment["Clest"].get(piece.slot)
            if name in known and (not have or armor.ARMOR[have].price < piece.price) \
                    and self.craft(name):
                g.bag.take(name)
                g.equipment["Clest"][piece.slot] = name
                self.note(f"made and wears {name}")
        # runes: fuse and learn what helps
        for rune, (kind, key) in FAT._rune_table().items():
            while rune in known and FAT.can_learn_rune(g, rune) is None and \
                    FAT.can_fuse_rune(g, rune) is None:
                if kind == "skill" and not active_skills.SKILLS[key].usable_with(
                        g.clest.weapon.cls):
                    break
                FAT.fuse_rune(g, rune)
                FAT.learn_rune_item(g, rune)
                self.made["rune_" + key] += 1
        for rune in [r for r in g.bag.items if r in FAT._rune_table()]:
            while g.bag.count(rune) and FAT.can_learn_rune(g, rune) is None:
                FAT.learn_rune_item(g, rune)            # dropped runes
                self.made["rune_" + FAT._rune_table()[rune][1]] += 1
        # heals: the strongest known brew up to the stock
        brews = sorted((n for n, v in FAT.BREWS.items() if v[2].get("heal") and n in known),
                       key=lambda n: -FAT.BREWS[n][2]["heal"])
        have = sum(g.bag.count(n) for n, v in FAT.BREWS.items() if v[2].get("heal"))
        for name in brews:
            while have < heals and self.craft(name):
                have += 1
        mp = [n for n, v in FAT.BREWS.items() if v[2].get("mp") and n in known]
        have = sum(g.bag.count(n) for n in mp)
        for name in mp:
            while have < drinks and self.craft(name):
                have += 1
        for name, keep in (("Bitter Dust", 2), ("Sap Snare", 2), ("Smudge Stick", 2)):
            while name in known and g.bag.count(name) < keep and self.craft(name):
                pass
        # an oil for the area if none is on
        if not FAT.oil_line(g):
            fams = set(self.area_enemies())
            order = (["Salt Oil"] if fams & FAT.SHELLED else []) + \
                    (["Ember Oil"] if fams & FAT.PLANTS else []) + ["Muck Oil"]
            for name in order:
                if name in known and (g.bag.count(name) or self.craft(name)):
                    FAT.apply_oil(g, name)
                    self.made["oiled_" + name] += 1
                    break

    def area_enemies(self):
        return {e for row in self.g.world.area.grid for patch in row if patch
                for e in getattr(patch, "enemies", {})}

    def learn_passives(self):
        """Left-over Skill Points go into the Passive Web."""
        g = self.g
        tree = FAT.passive_tree(g)
        order = PASSIVE_ORDER[self.build]
        while tree.points and tree.points > 0:
            keys = [k for k in order if not tree.why_not_learn(k)]
            if self.p["points"] == "random":
                keys = [k for k in FAT.PASSIVE_NODES if k not in tree.roots
                        and not tree.why_not_learn(k)]
                self.rng.shuffle(keys)
            if not keys:
                break
            tree.learn(keys[0])
            self.note(f"passive {keys[0]}")
        FAT._fat(g)["passives"] = sorted(tree.learned - set(tree.roots))
        g.clest.refresh()

    def shop(self):
        g = self.g
        reserve = 0                      # the wild Lotus is free
        if self.p["shop"] == "armor":
            self.buy_armor(reserve)
        for item in BUILDS[self.build]["weapons"]:
            cur = g.equipment["Clest"].get("Weapon")
            if self.c["bought_" + item]:
                continue
            if g.copper - PRICES[item] >= reserve:
                g.copper -= PRICES[item]
                self.copper_out["weapons"] += PRICES[item]
                g.equipment["Clest"]["Weapon"] = item
                self.c["bought_" + item] += 1
                self.note(f"bought {item} (had {cur})")
            elif self.p["shop"] == "save":
                reserve = PRICES[item]       # saving for it: no armor
            break
        if self.p["shop"] != "armor":
            self.buy_armor(reserve)
        g.clest.refresh()

    def buy_armor(self, reserve):
        g = self.g
        for tier in ARMOR_TIERS:
            for item in tier:
                slot = armor.ARMOR[item].slot
                have = g.equipment["Clest"].get(slot)
                if have and PRICES.get(have, 0) >= PRICES[item]:
                    continue
                if g.copper - PRICES[item] >= reserve:
                    g.copper -= PRICES[item]
                    self.copper_out["armor"] += PRICES[item]
                    g.equipment["Clest"][slot] = item
                    self.note(f"bought {item}")

    def ready(self):
        st = self.area_stats[self.area]
        fights, share = self.p["move_on"]
        return len(self.recent) >= 20 and sum(self.recent) / len(self.recent) >= share \
            and st["fights"] >= fights

    def move_on(self):
        gate = GATES.get(self.area)
        if gate and gate in combat.ENEMIES and self.bosses.get(gate, ("",))[0] != "win":
            full_heal(self.g)   # rests to full, then tries the gate
            self.gate_tries[gate] += 1
            res = self.battle(gate, can_run=False)
            self.bosses[gate] = (res, round(self.day, 1), self.g.pine.level,
                                 self.gate_tries[gate])
            self.note(f"{gate} (try {self.gate_tries[gate]}): {res}")
            if res != "win":
                self.recent.clear()     # back to grinding, then try again
                return
        boss = MINIBOSS.get(self.area)
        if boss and boss not in self.bosses:
            full_heal(self.g)   # bot rests to full before a boss
            res = self.battle(boss, can_run=False)
            self.bosses[boss] = (res, round(self.day, 1), self.g.pine.level)
            self.note(f"{boss}: {res}")
        if self.area_i + 1 < len(ROUTE):
            self.area_i += 1
            self.g.world.change_area(self.area)
            self.recent.clear()
            self.arrive[self.area] = round(self.day, 1)
            self.note(f"-> {self.area} (Pine lv{self.g.pine.level})")

    def play(self):
        g = self.g
        steps = 0
        while self.day < self.days and steps < 40000:
            steps += 1
            c, p = g.clest, g.pine
            if c.now("HP") < c.most("HP") * self.p["rest"] \
                    or p.now("HP") < p.most("HP") * (self.p["rest"] - 0.1) \
                    or c.now("SP") < 30:
                self.rest()
            elif g.bag.free_slots == 0 or self.day - self.last_city > self.p["city"]:
                self.city()
            elif self.ready():
                self.city()
                self.move_on()
            else:
                self.hunt()
        return self.summary()

    def summary(self):
        g = self.g
        areas = {}
        for a in ROUTE:
            st = self.area_stats.get(a)
            if not st:
                continue
            areas[a] = {"arrive_day": self.arrive.get(a), "fights": st["fights"],
                        "win": round(st["wins"] / max(1, st["fights"]), 3),
                        "defeats": st["defeats"], "pine_ko": st["pine_ko"],
                        "ran": st["ran"],
                        "hours": {k[4:]: round(v / 60) for k, v in st.items() if k.startswith("min_")},
                        "xp": round(self.c["xp_" + a], 1)}
        return {"build": self.build, "personality": self.personality,
                "reward_weapon": getattr(self, "reward_weapon", None),
                "skills": sorted(g.clest.active_skills),
                "metrics": {f"{a}|{e}": dict(m) for (a, e), m in self.metrics.items()},
                "copper_area": dict(self.copper_area),
                "skill_uses": dict(self.skill_uses),
                "made": dict(self.made),
                "passives": list(FAT._fat(g).get("passives", [])),
                "runes": dict(FAT._fat(g).get("runes", {})),
                "bags": list(FAT.bags_on(g)),
                "packs": {k: v for k, v in self.c.items() if k.startswith("pack_")},
                "seed": self.seed, "days": round(self.day, 1),
                "reached": self.area, "pine_level": g.pine.level,
                "weapon": g.equipment["Clest"].get("Weapon"), "copper": g.copper,
                "copper_in": dict(self.copper_in), "copper_out": dict(self.copper_out),
                "bosses": self.bosses, "areas": areas,
                "enemies": {f"{a}|{e}": v for (a, e), v in self.enemy_stats.items()},
                "levels": {f"{a}|{e}": [[el, pl, res, n] for (el, pl, res), n in c.items()]
                           for (a, e), c in self.levels.items()},
                "timeline": self.timeline}


def journey(n=5, days=60, seed=200):
    names, kinds = list(BUILDS), list(PERSONALITIES)
    # every build meets every personality: the build changes each bot, the
    # personality each full round of builds (30 bots cover all pairs)
    rows = []
    try:
        for i in range(n):
            rows.append(Journey(names[i % len(names)], seed + i, days,
                                personality=kinds[(i // len(names)) % len(kinds)]).play())
            if n > 20 and (i + 1) % 25 == 0:   # progress on the console (stderr)
                print(f"  {i + 1}/{n} bots done", file=sys.stderr, flush=True)
    except KeyboardInterrupt:
        # Ctrl+C: keep the bots that finished; the report and JSON still get
        # written for them (the bot in progress is dropped).
        print(f"\n  stopped: reporting the {len(rows)} bots that finished",
              file=sys.stderr, flush=True)
        if not rows:
            raise
    return rows


# Above this many bots the report skips each bot's own block (the JSON
# still has every bot) so the text stays readable.
DETAIL_BOTS = 100


def print_journey(rows):
    print(f"\n== Journey: {len(rows)} bots, {rows[0]['days']:.0f} days max")
    if len(rows) > DETAIL_BOTS:
        print(f"   (more than {DETAIL_BOTS} bots: each bot's own block is left out here;"
              f" it is in the JSON)")
    for r in (rows if len(rows) <= DETAIL_BOTS else []):
        print(f"\n-- {r.get('personality', '')} {r['build']} seed {r['seed']}: reached {r['reached']} day {r['days']}, "
              f"Pine lv{r['pine_level']}, {r['weapon']}, copper {r['copper']}")
        print(f"   in {r['copper_in']} out {r['copper_out']}")
        print(f"   bosses {r['bosses']}")
        for a, s in r["areas"].items():
            print(f"   {a:18} {s}")
    agg = collections.defaultdict(lambda: [0, 0, 0])
    for r in rows:
        for k, v in r["enemies"].items():
            for i in range(3):
                agg[k][i] += v[i]
    print("\n   by personality (furthest area, Pine lv, defeats, weapons bought, gate tries):")
    byp = collections.defaultdict(list)
    for r in rows:
        byp[r.get("personality", "?")].append(r)
    for name, rs in byp.items():
        far = statistics.mean(ROUTE.index(r["reached"]) for r in rs)
        pine = statistics.mean(r["pine_level"] for r in rs)
        dead = statistics.mean(sum(a["defeats"] for a in r["areas"].values()) for r in rs)
        bought = sum(1 for r in rs if r["copper_out"].get("weapons"))
        tries = statistics.mean((r["bosses"].get("Bandit Chief") or (0, 0, 0, 0))[-1] for r in rs)
        armor = statistics.mean(r["copper_out"].get("armor", 0) for r in rs)
        reward = sum(1 for r in rs if r.get("reward_weapon"))
        print(f"   {name:9} {len(rs)} bots  area {far:4.1f} ({ROUTE[round(far)]})  "
              f"Pine {pine:4.1f}  defeats {dead:4.1f}  weapons bought {bought}/{len(rs)}  "
              f"Wren's weapon {reward}/{len(rs)}  armor {armor:4.0f}c  gate tries {tries:3.1f}")
        learned = statistics.mean(len(r.get("skills", [])) for r in rs)
        fights = sum(sum(a["fights"] for a in r["areas"].values()) for r in rs)
        uses = sum(sum(r.get("skill_uses", {}).values()) for r in rs)
        print(f"   {'':9} skills learned {learned:3.1f}  skill uses per fight {uses / max(1, fights):4.2f}")
    print("\n   fatten plan (per bot, averages): crafted, runes learned, passives, bags")
    for name in PERSONALITIES:
        rs = [r for r in rows if r["personality"] == name]
        if not rs:
            continue
        made = statistics.mean(sum(v for k, v in r.get("made", {}).items()
                                   if not k.startswith(("rune_", "lit_", "oiled_"))) for r in rs)
        runes = statistics.mean(len(r.get("runes", {})) for r in rs)
        passives = statistics.mean(len(r.get("passives", [])) for r in rs)
        bags = statistics.mean(len(r.get("bags", [])) for r in rs)
        print(f"   {name:9} crafted {made:5.1f}  runes {runes:4.1f}  web passives {passives:4.1f}"
              f"  bags {bags:3.1f}")
    made = collections.Counter()
    for r in rows:
        made.update(r.get("made", {}))
    print("   most made: " + ", ".join(f"{k} {n}" for k, n in made.most_common(25)))
    packs = collections.Counter()
    for r in rows:
        packs.update(r.get("packs", {}))
    total = max(1, sum(packs.values()))
    print("   fights by enemy count (squads): " + ", ".join(
        f"{n} enemy {packs[f'pack_{n}'] / total * 100:4.1f}%" for n in (1, 2, 3)))
    print("\n   skill uses by build:")
    byb = collections.defaultdict(collections.Counter)
    for r in rows:
        byb[r["build"]].update(r.get("skill_uses", {}))
    for name, cnt in byb.items():
        print(f"   {name:9} " + ", ".join(f"{k} {n}" for k, n in cnt.most_common()))

    # levels: enemy level minus Pine's level at the start of each fight
    lv = collections.defaultdict(list)          # "area|enemy" -> [(el, pl, res)]
    for r in rows:
        for k, entries in r.get("levels", {}).items():
            for el, pl, res, n in entries:
                lv[k] += [(el, pl, res)] * n

    def level_text(fights):
        if not fights:
            return ""
        diffs = [el - pl for el, pl, _ in fights]
        return (f"enemy lv {statistics.mean(f[0] for f in fights):4.1f}  "
                f"Pine lv {statistics.mean(f[1] for f in fights):4.1f}  "
                f"diff {statistics.mean(diffs):+5.1f} ({min(diffs):+d}..{max(diffs):+d})")

    print("\n   enemy record across bots (win/lose/ran), levels (diff = enemy - Pine):")
    for k, v in sorted(agg.items()):
        tot = sum(v)
        print(f"   {k:42} {str(v):14} win {v[0]/max(1,tot)*100:3.0f}%   {level_text(lv.get(k, []))}")

    print("\n   fight shape by enemy: rounds per fight, kill-speed ratio (rounds the enemy\n"
          "   would need to kill Clest / rounds Clest needed; aim ~2+), worst enemy turn\n"
          "   as % of Clest's max HP (average of each fight's worst, and the single worst):")
    mt = collections.defaultdict(collections.Counter)
    for r in rows:
        for k, m in r.get("metrics", {}).items():
            for f, v in m.items():
                if f == "worst_pct":
                    mt[k][f] = max(mt[k][f], v)
                else:
                    mt[k][f] += v
    for k in sorted(mt):
        m = mt[k]
        n = max(1, m["fights"])
        ratio = f"{m['ratio_sum'] / m['ratio_n']:4.1f}" if m["ratio_n"] else "  - "
        print(f"   {k:42} rounds {m['rounds'] / n:4.1f}  kill-speed {ratio}  "
              f"worst turn {m['worst_sum'] / n:3.0f}% avg, {m['worst_pct']:3.0f}% max  ({m['fights']:.0f} fights)")

    print("\n   time and money by area (in-game hours per fight, incl. travel/rest/city;"
          "\n   copper per day spent there, from sales and quests):")
    for area in ROUTE:
        hours, fights, days, cop = 0.0, 0, 0.0, 0
        for r in rows:
            s = r["areas"].get(area)
            if not s:
                continue
            hours += sum(s["hours"].values())
            fights += s["fights"]
            days += sum(s["hours"].values()) / 24
            cop += r.get("copper_area", {}).get(area, 0)
        if fights:
            print(f"   {area:20} {hours / fights:5.1f} h per fight   "
                  f"{cop / max(0.1, days):5.1f} copper per day")

    print("\n   levels by area (all fights):")
    by_area = collections.defaultdict(list)
    for k, fights in lv.items():
        by_area[k.split("|")[0]] += fights
    for area in ROUTE:
        if by_area.get(area):
            print(f"   {area:20} {level_text(by_area[area])}")

    print("\n   win rate by level difference (enemy - Pine):")
    by_diff = collections.defaultdict(lambda: [0, 0])
    for fights in lv.values():
        for el, pl, res in fights:
            by_diff[el - pl][0] += res == "win"
            by_diff[el - pl][1] += 1
    for d in sorted(by_diff):
        w, n = by_diff[d]
        print(f"   {d:+3d}: {w / n * 100:4.0f}% of {n} fights")


# ------------------------------------------------------------------ tune

NATIVE = {   # enemy -> the area it is tuned for
    "Thistle Bee": "Windworn Highlands", "Bark Sprite": "Looming Forest",
    "Dust Sprite": "Mucky Swamp", "Ember Sprite": "Charred Hillside",
    "Sand Skitter": "Saltwind Coast", "Tidepool Snapper": "Saltwind Coast",
    "Spore Puff": "Hollowroot Weald", "Glade Wisp": "Hollowroot Weald",
    "Thicket Lurker": "Hollowroot Weald", "Mire Toad": "Sunken Fen",
    "Reed Stalker": "Sunken Fen", "Crag Hawk": "Windworn Highlands",
    "Stone Warden": "Windworn Highlands", "Obsidian Crawler": "Ember Ridge",
    "Magma Centipede": "Cinder Caldera", "Vent Imp": "Cinder Caldera",
    **{boss: area for area, boss in MINIBOSS.items()},
}
# Targets against the party of the area (Pine lv = one under the area's
# lowest level, as the journey bots arrive, Pine lv 1 in old areas without a level band, shop gear, no Clest skills or items), averaged over the builds:
# normals cost this share of Clest's max HP per fight (base-game Lush
# sprites cost a level-1 party 10-29%); minibosses are won this often.
HP_TARGET = {"Lush Expanse": 0.20, "Looming Forest": 0.22,
             "Mucky Swamp": 0.22, "Charred Hillside": 0.22,
             "Saltwind Coast": 0.25, "Hollowroot Weald": 0.27,
             "Sunken Fen": 0.30, "Windworn Highlands": 0.30,
             "Ember Ridge": 0.33, "Cinder Caldera": 0.35}
BOSS_WIN = 0.75
TUNE_UNDER = 1     # tune against a party this many Pine levels under the band


def measure(enemy, area, fights=60, seed=11, builds=("Balanced", "Brute", "Duelist")):
    levels = G.AREA_LEVELS.get(area)
    # journey bots reach each new area 1-2 Pine levels under its band
    plevel = max(1, levels[0] - TUNE_UNDER) if levels else 1
    hp_frac, wins, n = 0.0, 0, 0
    for build in builds:
        g = party(seed, build, plevel, tier_for(plevel))
        g.rng = random.Random(f"tune:{seed}:{enemy}:{build}")
        if combat.ENEMIES[enemy].get("starred") and "Ward" not in g.pine.spells:
            g.pine.spells.append("Ward")
            g.pine.equip_spell("Ward")
        for _ in range(fights):
            full_heal(g)
            r = fight(g, combat.make_enemy(enemy, g.rng, levels), can_run=False)
            hp_frac += min(1.0, r["clest_hp_lost"] / g.clest.most("HP"))
            wins += r["result"] == "win"
            n += 1
    return hp_frac / n, wins / n


def tune(fights=60):
    """Find, per new enemy, one multiplier for HP and ATK that hits its
    area's target. Returns {enemy: {"hp": .., "atk": ..}}."""
    out = {}
    for enemy, area in NATIVE.items():
        base = dict(combat.ENEMIES[enemy])
        boss = bool(base.get("starred"))
        lo, hi = 0.5, 2.5
        for _ in range(9):
            m = (lo + hi) / 2
            combat.ENEMIES[enemy].update(hp=round(base["hp"] * m), atk=round(base["atk"] * m))
            hp, win = measure(enemy, area, fights)
            harder = (win < BOSS_WIN) if boss else (hp > HP_TARGET[area])
            lo, hi = (lo, m) if harder else (m, hi)
        m = (lo + hi) / 2
        new = {"hp": round(base["hp"] * m), "atk": round(base["atk"] * m)}
        combat.ENEMIES[enemy].update(new)
        hp, win = measure(enemy, area, fights * 2, seed=12)
        combat.ENEMIES[enemy].update(hp=base["hp"], atk=base["atk"])
        out[enemy] = new
        print(f"{enemy:18} {area:18} x{m:4.2f}  hp {base['hp']}->{new['hp']}  "
              f"atk {base['atk']}->{new['atk']}  check: {hp*100:.0f}% HP lost, {win*100:.0f}% wins",
              flush=True)
    return out


# ------------------------------------------------------------------ openings

# First weapon (New Game pick) -> what the bot buys next, same class.
UPGRADES = {
    "Dagger": ["Obsidian Fang"], "Sword": ["Bog Iron Sword", "Thornbrand"],
    "Dual Blades": ["Dewsilk Twins"], "Greatsword": ["Bog Iron Greatsword"],
    "Axe": ["Ember Hatchet"], "Hammer": ["Ironbark Maul", "Golemfist"],
    "Spear": ["Reed Pike"], "Staff": ["Sprite-Glass Staff"],
    "Bow": ["Heartwood Longbow"],
}
OPENING_BUILDS = {"BRU": {"BRU": 3}, "DEX": {"DEX": 3},
                  "Mixed": {"BRU": 1, "DEX": 1, "VIT": 1, "TEN": 1}}


def openings(seeds=4, days=90, seed=300):
    rows = []
    starts = getattr(G, "STARTING_WEAPONS", tuple(UPGRADES))
    for w in starts:
        for bname, attrs in OPENING_BUILDS.items():
            key = f"{w}/{bname}"
            BUILDS[key] = {"attrs": attrs, "weapons": UPGRADES.get(w, [])}
            for i in range(seeds):
                r = Journey(key, seed + i, days, start=w).play()
                r["start"], r["attrs_build"] = w, bname
                rows.append(r)
    return rows


def print_openings(rows):
    print(f"\n== Openings: {len(rows)} bots, {rows[0]['days']:.0f} days")
    print(f"{'start/build':20}{'final area':>11}{'Pine':>6}{'Lush days':>10}"
          f"{'defeats':>9}{'win%':>6}{'bosses won':>12}{'bought':>8}")
    by = collections.defaultdict(list)
    for r in rows:
        by[(r["start"], r["attrs_build"])].append(r)
    for (w, b), rs in by.items():
        area = statistics.mean(ROUTE.index(r["reached"]) for r in rs)
        pine = statistics.mean(r["pine_level"] for r in rs)
        lush = statistics.mean(r["areas"].get("Saltwind Coast", {}).get("arrive_day") or r["days"] for r in rs)
        defeats = statistics.mean(sum(a["defeats"] for a in r["areas"].values()) for r in rs)
        f = sum(a["fights"] for r in rs for a in r["areas"].values())
        wins = sum(round(a["win"] * a["fights"]) for r in rs for a in r["areas"].values())
        bw = sum(v[0] == "win" for r in rs for v in r["bosses"].values())
        bt = sum(len(r["bosses"]) for r in rs)
        bought = statistics.mean(r["copper_out"].get("weapons", 0) > 0 for r in rs)
        print(f"{w+'/'+b:20}{area:11.1f}{pine:6.1f}{lush:10.1f}{defeats:9.1f}"
              f"{wins/max(1,f)*100:6.0f}{bw:>7}/{bt:<4}{bought*100:7.0f}%")
    print("final area: " + ", ".join(f"{i} {a}" for i, a in enumerate(ROUTE)))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("part", nargs="?", default="all", choices=["all", "ladder", "journey", "tune", "openings"])
    ap.add_argument("--fights", type=int, default=300)
    ap.add_argument("--bots", type=int, default=5)
    ap.add_argument("--days", type=float, default=60)
    ap.add_argument("--seed", type=int, default=200)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    out = {}
    if a.part == "openings":
        out["openings"] = openings(a.bots, a.days, a.seed)
        print_openings(out["openings"])
    if a.part == "tune":
        out["tune"] = tune()
    if a.part in ("all", "ladder"):
        out["ladder"] = ladder(a.fights)
        print_ladder(out["ladder"])
    if a.part in ("all", "journey"):
        out["journey"] = journey(a.bots, a.days, a.seed)
        print_journey(out["journey"])
    pool = PT["xp_pool"]()
    out["xp_pool"] = {k: v for k, v in pool.items()}
    print(f"\n== XP pool: {pool['total']} XP -> Pine lv{pool['max_pine_level']} max")
    if a.json:
        with open(a.json, "w") as fh:
            big = a.part in ("all", "journey") and a.bots > DETAIL_BOTS
            json.dump(out, fh, indent=None if big else 1, default=str)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
