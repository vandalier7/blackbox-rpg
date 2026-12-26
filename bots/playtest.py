"""
bots/playtest.py - headless bot playtests for balance.

Runs the game's real rules (game.Game, combat.Battle, rules.py, lotus.py,
city.py prices) with no screen, driven by simple bots. Nothing in the game
is changed: the bots only call the same functions the menus call.

Two parts:
  matrix    every weapon against every enemy, fresh level-1 party, many
            fights each. Win rate, rounds, HP lost, speed bonuses.
  campaign  N bots ("builds") play the Lush Expanse loop for some game
            days: hunt, rest, go to the city, sell, rent the Lotus, feed
            Pine, spend Clest's points, buy gear. One line of stats each.

Run from the rpg folder:
    python bots/playtest.py                  # both parts, 5 bots, 14 days
    python bots/playtest.py matrix --fights 2000
    python bots/playtest.py campaign --bots 5 --days 21 --json out.json

What the bots don't do (simplifications): quests are never started (no
quest mods, no Ward, no Flower Overgrowth hunts in the campaign), camps
and cooking are skipped (Rest anywhere stands in for Camp > Rest),
walking takes 20 min per patch step by straight-line distance, they stay
in the Lush Expanse, and the Inn/Lotus city walking time is ignored.
Keep it easy to rerun: it reads every number from the game modules, so
balance edits and new combat actions show up here on the next run (new
Clest actions need a line in `clest_choice`).
"""

import argparse
import collections
import json
import os
import random
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import tui                      # noqa: E402
tui.sfx = lambda *a, **k: None  # no sound in headless runs
import combat                   # noqa: E402
import game as G                # noqa: E402
import lotus                    # noqa: E402
import city                     # noqa: E402
import rules                    # noqa: E402
import weapons                  # noqa: E402
import armor                    # noqa: E402


# ------------------------------------------------------------------ fights

def clest_choice(b, policy):
    """Clest's menu choice (combat.ATTACK/DEFEND/RUN) and its name.
    policy: dict with 'run_below' (HP fraction, or None to never run) and
    optionally 'skill': f(battle) -> a skill key to use this turn, or None."""
    c = b.clest
    if policy.get("run_below") and b.can_run and \
            c.now("HP") < c.most("HP") * policy["run_below"] and \
            b.enemy.now("HP") > b.enemy.most("HP") * 0.4:
        return combat.RUN, "run"
    pick = policy.get("skill") and policy["skill"](b)
    if pick:
        b.pending_skill = pick
        return combat.SKILL, "skill"
    if b.can_attack():
        return combat.ATTACK, "attack"
    return combat.DEFEND, "defend"


def check_result(b):
    """Same result rules as the live squad battle."""
    if b.result is not None:
        return
    if not b.clest.alive:
        b.result = "lose"
    elif not any(e.alive for e in b.enemies):
        b.result = "win"


def pine_choice(b, policy=None):
    """Bot-only support decisions. The game never chooses for Pine."""
    from testcontent import squads, fatten, turnflow
    p, c = b.pine, b.clest
    if policy and policy.get("pine"):
        act = policy["pine"](b)
        if act:
            return act
    def can(name):
        return name in p.equipped_spells() and p.now("MP") >= turnflow.spell_cost(b, name)
    if c.now("HP") < c.most("HP") * .35:
        for item in combat.BATTLE_ITEMS:
            if combat.BATTLE_ITEMS[item] and b.game.bag.count(item):
                return ("item", item, c)
    special = fatten._spell_ai(b)
    if special:
        return ("spell", special, c)
    if can("Ward") and b.ward <= 3:
        threat = b.keeper_assess()
        if threat["ward_value"] > 0 and (threat["immediate"] >= c.now("HP") * .25 or
                                          threat["net_loss"] >= c.now("HP") * .4):
            return ("spell", "Ward", c)
    if c.now("HP") >= c.most("HP") * .5 and p.equipped_spells() and p.now("MP") < max(turnflow.spell_cost(b, n) for n in p.equipped_spells()):
        for item in combat.BATTLE_ITEMS:
            if squads.item_effect(item).get("mp") and b.game.bag.count(item):
                return ("item", item, p)
    if can("Regenerate") and b.regen < combat.REGEN_CAP and (
            b.regen == 0 or c.now("HP") < c.most("HP")):
        return ("spell", "Regenerate", c)
    return ("wait",)


def declare_round(b, policy, bonus, choose=None, on_choice=None):
    from testcontent import turnflow, squads
    decs = []
    if b.pine.alive:
        act = pine_choice(b, policy)
        decs.append(turnflow.Declaration(b.pine, act[:2], act[2] if len(act) > 2 else None))
    for _ in range(2 if bonus is b.clest else 1):
        squads.retarget(b)
        choice, name = choose() if choose else clest_choice(b, policy)
        key, b.pending_skill = b.pending_skill, None
        if key and any(d.skill == key for d in decs):
            choice, name, key = (combat.ATTACK, "attack", None) if b.can_attack() else (combat.DEFEND, "defend", None)
        import active_skills
        targeted = choice == combat.ATTACK or (key and (active_skills.SKILLS[key].power is not None or key == "r_hunters_mark"))
        d = turnflow.price(b, turnflow.Declaration(b.clest, choice, b.target if targeted else None, key))
        b.clest.change("SP", -d.sp)
        decs.append(d)
        if on_choice:
            on_choice(name)
    return decs


def fight(g, enemy, policy=None, can_run=True, max_rounds=200):
    """Run one battle exactly like BattleScreen.run, headless.
    Returns a dict of stats."""
    policy = policy or {}
    b = combat.Battle(g, enemy, can_run=can_run)
    log = []
    b.say = lambda text, icon=None, color=None: log.append(text)
    st = collections.Counter({k: 0 for k in (
        "clest_attack", "clest_defend", "clest_run", "clest_miss",
        "enemy_miss", "enemy_turns", "extra_clest", "extra_enemy",
        "regen_casts", "ward_casts", "potions", "thorns")})
    hp0 = {"Clest": g.clest.now("HP"), "Pine": g.pine.now("HP")}
    group = list(enemy) if isinstance(enemy, (list, tuple)) else [enemy]   # 1-3 enemies
    e_hp0 = sum(e.now("HP") for e in group)
    mp0 = g.pine.now("MP")
    rounds = 0

    from testcontent import turnflow
    check_result(b)
    while b.result is None and rounds < max_rounds:
        rounds += 1
        bonus, b.extra = b.extra, None
        if bonus:
            st["extra_clest" if bonus is b.clest else "extra_enemy"] += 1
        decs = declare_round(b, policy, bonus, on_choice=lambda name: st.update(["clest_" + name]))
        st["enemy_turns"] += len([e for e in b.enemies if e.alive]) + int(bonus in b.enemies)
        turnflow.resolve(b, decs, bonus, lambda: check_result(b))
    b.finish()      # like BattleScreen: statuses and their mods come off
    for line in log:
        if line.startswith("Clest misses"):
            st["clest_miss"] += 1
        elif "misses" in line:
            st["enemy_miss"] += 1
        elif line.startswith("Pine: <Regenerate>"):
            st["regen_casts"] += 1
        elif line.startswith("Pine: <Ward>"):
            st["ward_casts"] += 1
        elif line.startswith("Pine: Health Potion"):
            st["potions"] += 1
        elif line.startswith("Thorny"):
            st["thorns"] += 1
    return {
        "result": b.result or "timeout", "rounds": rounds,
        "enemy": group[0].name, "enemy_level": group[0].level,
        "clest_hp_lost": max(0, hp0["Clest"] - g.clest.now("HP")),
        "pine_hp_lost": max(0, hp0["Pine"] - g.pine.now("HP")),
        "dealt": e_hp0 - sum(e.now("HP") for e in group),
        "pine_mp_used": max(0, mp0 - g.pine.now("MP")),
        "clest_sp_end": g.clest.now("SP"),
        "battle": b, **st}


# ------------------------------------------------------------------ setup

def new_game(seed, weapon="Dual Blades", attrs=None, gear=(), ward=False):
    g = G.Game(seed=seed)
    g.started = True
    if weapon != "Barehanded":
        g.bag.take("Dual Blades")
        g.equipment["Clest"]["Weapon"] = weapon
    for item in gear:
        g.equipment["Clest"][armor.ARMOR[item].slot] = item
    if attrs:
        g.clest.attrs.update(attrs)
    if ward and "Ward" not in g.pine.spells:
        g.pine.spells.append("Ward")
        g.pine.equip_spell("Ward")
    g.clest.refresh(fill=True)
    return g


def full_heal(g):
    for who in (g.clest, g.pine):
        for s in who.stats.values():
            s[0] = s[1]


# ------------------------------------------------------------------ matrix

MATRIX_WEAPONS = list(weapons.WEAPONS)
MATRIX_ENEMIES = ["Grass Sprite", "Flower Sprite", "Rock Sprite",
                  "Muddle Sprite", "Flower Overgrowth"]


def matrix(fights=1000, seed=7, attrs=None, gear=(), label="level 1"):
    """Every weapon vs every enemy, full HP each fight, no running.
    Pine has Ward only against the Flower Overgrowth (the game requires it)."""
    out = []
    for w in MATRIX_WEAPONS:
        for e in MATRIX_ENEMIES:
            ward = e == "Flower Overgrowth"
            g = new_game(seed, w, attrs, gear, ward=ward)
            g.rng = random.Random(f"{seed}:{w}:{e}")
            rows = []
            for _ in range(fights):
                full_heal(g)
                enemy = combat.make_enemy(e, g.rng)
                rows.append(fight(g, enemy))
            wins = [r for r in rows if r["result"] == "win"]
            out.append({
                "setup": label, "weapon": w, "enemy": e,
                "win": len(wins) / fights,
                "rounds": statistics.mean(r["rounds"] for r in rows),
                "clest_hp_lost": statistics.mean(r["clest_hp_lost"] for r in rows),
                "pine_hp_lost": statistics.mean(r["pine_hp_lost"] for r in rows),
                "hit": 1 - sum(r["clest_miss"] for r in rows) /
                       max(1, sum(r["clest_attack"] for r in rows)),
                "defends": statistics.mean(r["clest_defend"] for r in rows),
                "extra_clest": statistics.mean(r["extra_clest"] for r in rows),
                "extra_enemy": statistics.mean(r["extra_enemy"] for r in rows),
                "timeouts": sum(r["result"] == "timeout" for r in rows),
                "atk": g.clest.atk, "spd": g.clest.spd,
                "acc": g.clest.accuracy_rating,
            })
    return out


def print_matrix(rows):
    by = collections.defaultdict(dict)
    for r in rows:
        by[r["weapon"]][r["enemy"]] = r
    short = {"Grass Sprite": "Grass", "Flower Sprite": "Flower",
             "Rock Sprite": "Rock", "Muddle Sprite": "Muddle",
             "Flower Overgrowth": "Overgr."}
    print(f"\n== Weapon x enemy ({rows[0]['setup']}): win% / avg rounds / avg Clest HP lost")
    print(f"{'weapon':12}{'ATK':>6}{'SPD':>5}{'ACC':>5} " +
          "".join(f"{short[e]:>18}" for e in MATRIX_ENEMIES))
    for w, cells in by.items():
        any_ = next(iter(cells.values()))
        line = f"{w:12}{any_['atk']:6.1f}{any_['spd']:5.1f}{any_['acc']:5.0f} "
        for e in MATRIX_ENEMIES:
            r = cells[e]
            line += f"{r['win']*100:6.0f}%{r['rounds']:5.1f}r{r['clest_hp_lost']:5.0f}hp"
        print(line)


# ------------------------------------------------------------------ campaign

BUILDS = {
    # name: weapon wishlist (in buying order), armor wishlist,
    #       attribute weights for spending points
    "Brute":    {"weapons": ["Axe", "Greatsword"],
                 "armor": ["Leather Vest", "Leather Cap"],
                 "attrs": {"BRU": 3}},
    "Duelist":  {"weapons": ["Dual Blades"],
                 "armor": ["Leather Boots", "Leather Cap", "Leather Vest"],
                 "attrs": {"DEX": 3}},
    "Lancer":   {"weapons": ["Spear"],
                 "armor": ["Leather Vest", "Leather Boots"],
                 "attrs": {"DEX": 2, "BRU": 1}},
    "Tank":     {"weapons": ["Hammer"],
                 "armor": ["Iron Breastplate", "Iron Helm", "Iron Greaves", "Iron Sabatons"],
                 "attrs": {"VIT": 2, "TEN": 1}},
    "Balanced": {"weapons": ["Sword"],
                 "armor": ["Chainmail", "Leather Boots"],
                 "attrs": {"BRU": 1, "DEX": 1, "VIT": 1}},
}

TIERS = ["Grass Sprite", "Flower Sprite", "Muddle Sprite", "Rock Sprite"]
SHOP_PRICES = {name: price for tabs in city.STOCK["weaponsmith"].values()
               for name, price, _ in tabs}
SHOP_PRICES.update({n: a.price for n, a in armor.ARMOR.items()})
CAMPAIGN_POLICY = {"run_below": 0.25}


class Bot:
    def __init__(self, name, build, seed, days, loan=True, hoard=True):
        self.name, self.build, self.seed, self.days = name, build, seed, days
        self.g = g = new_game(seed)
        g.equipment["Clest"]["Weapon"] = "Dual Blades"
        self.rng = random.Random(f"bot:{seed}")
        self.hoard = hoard
        self.fights = []
        self.c = collections.Counter()
        self.record = collections.defaultdict(lambda: [0, 0])  # enemy -> [wins, tries]
        self.timeline = []          # (day, event)
        self.copper_earned = collections.Counter()
        self.copper_spent = collections.Counter()
        self.xp_by_item = collections.Counter()
        self.last_city = 0.0
        if loan:
            # Quest 3 ("A Silver in Debt") lends 1 silver; sales repay it.
            g.copper += lotus.SILVER
            g.debts["Merchandise Trader"] = lotus.SILVER
            self.copper_earned["loan"] += lotus.SILVER

    # ---- helpers
    @property
    def day(self):
        return self.g.clock.now() / 86400

    def note(self, text):
        self.timeline.append((round(self.day, 2), text))

    def spend(self, minutes):
        self.g.spend(minutes)
        self.c["minutes_" + self.doing] += minutes

    def dist(self, a, b):
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    def walk_to(self, xy):
        """Straight-line steps, one travel ambush roll per step."""
        w = self.g.world
        while (w.x, w.y) != xy:
            if w.x != xy[0]:
                w.x += 1 if xy[0] > w.x else -1
            else:
                w.y += 1 if xy[1] > w.y else -1
            hit = rules.travel_ambush(w.here, G.COST["travel"], self.g.mods,
                                      self.g.rng, self.g.context())
            self.doing = "travel"
            self.spend(G.COST["travel"])
            if hit:
                self.c["travel_ambush"] += 1
                if self.battle(hit[1]) == "lose":
                    return False
        w.area.reveal(w.x, w.y, w.sight)
        return True

    def patches(self):
        a = self.g.world.area
        for x, y in a.cells():
            p = a.patch(x, y)
            if p.kind != "void":
                yield (x, y), p

    # ---- fighting
    def battle(self, name, can_run=True):
        g = self.g
        enemy = combat.make_enemy(name, g.rng, G.AREA_LEVELS.get(g.world.area.name))
        g.met.add(name)
        r = fight(g, enemy, CAMPAIGN_POLICY, can_run=can_run)
        r.pop("battle")
        r["day"] = round(self.day, 2)
        r["pine_level"] = g.pine.level
        r["weapon"] = g.equipment["Clest"].get("Weapon", "Barehanded")
        self.fights.append(r)
        self.record[name][1] += 1
        self.doing = "fight"
        self.spend(1)                       # fights take no game time; mark it
        self.c["minutes_fight"] -= 1
        if r["result"] == "win":
            self.record[name][0] += 1
            b = combat.Battle(g, enemy)
            drops = b.roll_drops()
            got_before = dict(g.bag.items)
            g.register_victory(name, drops)
            for item, n in drops.items():
                self.c["loot_" + item] += n
            lost = sum(n for n in drops.values()) - sum(
                g.bag.items.get(i, 0) - got_before.get(i, 0) for i in drops)
            self.c["loot_lost_bag_full"] += max(0, lost)
        elif r["result"] == "lose":
            self.c["defeats"] += 1
            minutes = g.recover_defeat()
            self.c["minutes_defeat"] += minutes
            self.note(f"defeated by {name} (lv{enemy.level}), lost {minutes/1440:.1f} days")
            self.in_city()
        elif r["result"] == "run":
            self.c["ran"] += 1
        return r["result"]

    def target(self):
        """Hardest tier we win >= 80% of recent tries, or the next one up
        if we haven't tried it enough."""
        best = TIERS[0]
        for name in TIERS:
            w, t = self.record[name]
            if t < 5 or w / t >= 0.8:
                best = name
                if t < 5:
                    break
            else:
                break
        return best

    def hunt(self):
        g = self.g
        name = self.target()
        here = (g.world.x, g.world.y)
        spots = [(xy, p) for xy, p in self.patches() if name in p.enemies]
        if not spots:
            name = "Grass Sprite"
            spots = [(xy, p) for xy, p in self.patches() if name in p.enemies]
        xy, patch = min(spots, key=lambda s: (self.dist(here, s[0]) * 0.1 - s[1].enemies[name]))
        if not self.walk_to(xy):
            return
        patch = g.world.here
        explore = patch.explored < 1.0 and self.rng.random() < 0.35
        rules.regrow(patch, g.clock.now(), g.mods)
        ctx = dict(g.context(), activity="explore" if explore else "hunt",
                   target=None if explore else name, enemies=list(patch.enemies))
        total = rules.explore_time(patch, g.mods, g.rng, ctx)
        if explore:
            gain = rules.explore_gain(patch, g.mods, g.rng, ctx)
            hits = rules.encounter_points(patch, total, g.mods, g.rng, ctx)
        else:
            gain = rules.side_gain(patch, g.mods, g.rng, ctx)
            hits = rules.encounter_points(patch, total, g.mods, g.rng, ctx,
                                          only={name}, focus=rules.FOCUS["encounter"])
        done = 0
        for t, enemy in hits + [(total, None)]:
            self.doing = "explore" if explore else "hunt"
            self.spend(t - done)
            if explore:
                got = rules.explore_finds(patch, t - done, lambda i: G.ITEMS[i][1],
                                          g.mods, g.rng, ctx, noticed=set())
                for item, n in got.items():
                    rec = g.acquire(item, n, source="found")
                    self.c["found_" + item] += rec
                    self.c["loot_lost_bag_full"] += n - rec
            done = t
            if enemy is None:
                break
            res = self.battle(enemy)
            if res == "lose" or not explore:
                break
            if g.clest.now("HP") < g.clest.most("HP") * 0.4:
                break
        if not explore and not hits:
            self.c["hunt_empty"] += 1
        patch.explored = min(1.0, patch.explored + gain * (done / total))
        if explore:
            patch.explores += 1

    def rest(self):
        g = self.g
        hours = g.rng.randint(*g.REST_HOURS)
        minutes = hours * 60
        hit = rules.rest_ambush(g.world.here, minutes, g.mods, g.rng,
                                dict(g.context(), start_time=g.clock.now()))
        g.resting = True
        self.doing = "rest"
        self.spend(hit[0] if hit else minutes)
        g.resting = False
        g.rest_gain = {}
        if hit:
            self.c["rest_ambush"] += 1
            self.battle(hit[1], can_run=False)

    # ---- city
    def go_to_city(self):
        g = self.g
        exit_xy = next((x, y) for (x, y, side), t in g.world.area.exits.items()
                       if t == "The City")
        if not self.walk_to(exit_xy):
            return
        g.enter_city("The City")
        self.in_city()
        g.city = None

    def sell(self, item, n=1):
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
        self.copper_earned["sales"] += got
        return got

    def xp_copies(self, item):
        """How many more of `item` Pine could eat for any XP."""
        s = lotus.state(self.g)
        times, n = s["consumed"].get(item, 0), 0
        while lotus.xp_for(self.g, item, G.ITEMS[item][1], times + n) > 0:
            n += 1
        return n

    def xp_left(self, item):
        s = lotus.state(self.g)
        return lotus.xp_for(self.g, item, G.ITEMS[item][1],
                            s["consumed"].get(item, 0))

    def in_city(self):
        g = self.g
        self.last_city = self.day
        self.c["city_trips"] += 1
        # what could Pine still eat for XP?
        edible = {i: n for i, n in g.bag.items.items()
                  if lotus.consumable(i) and self.xp_left(i) > 0}
        xp_on_hand = sum(self.xp_left(i) for i in edible)
        # Rent the Lotus if Pine has something worth eating and we can pay
        # (sell everything that gives no XP first).
        for item, n in list(g.bag.items.items()):
            if lotus.consumable(item) and item not in edible:
                self.sell(item, n)
        if xp_on_hand >= 5:
            price = lotus.price(g)
            if not lotus.active(g) and g.copper < price:
                # sell edible extras beyond what's worth XP
                pass
            if True:   # the wild Lotus in the Lush Expanse is free once claimed
                for item in list(edible):
                    while g.bag.count(item) and self.xp_left(item) > 0:
                        xp, lv = lotus.consume(g, item, G.ITEMS[item][1])
                        g.bag.take(item)
                        self.xp_by_item[item] += xp
                        self.spend_lotus_minute()
                        if lv:
                            self.note(f"Pine level {g.pine.level}")
                self.spend_points()
                # sleep in the Lotus: full rest
                g.resting = True
                self.doing = "rest"
                self.spend(g.rng.randint(*g.REST_HOURS) * 60)
                g.resting = False
                g.rest_gain = {}
            else:
                self.c["lotus_unaffordable"] += 1
                # Can't pay: keep the copies that still give XP, sell the
                # rest (hoard=False: keep just one of each).
                for item, n in list(g.bag.items.items()):
                    if lotus.consumable(item):
                        keep = self.xp_copies(item) if self.hoard else 1
                        if n > keep:
                            self.sell(item, n - keep)
        # sell anything left that gives no XP now; throw away what the
        # trader won't take (Trash) so the bag isn't clogged
        for item, n in list(g.bag.items.items()):
            if lotus.consumable(item) and self.xp_left(item) <= 0:
                if not self.sell(item, n):
                    g.bag.take(item, n)
                    self.c["discarded_" + item] += n
        # still full? drop the least valuable stacks of unsellable Trash
        while g.bag.free_slots == 0:
            trash = [i for i in g.bag.items
                     if G.ITEMS[i][1] == "Trash" and G.ITEMS[i][0] != "Quest"]
            if not trash:
                break
            i = trash[0]
            self.c["discarded_" + i] += g.bag.count(i)
            g.bag.take(i, g.bag.count(i))
        self.shop()

    def spend_lotus_minute(self):
        self.doing = "lotus"
        self.spend(lotus.CONSUME["minutes"])

    def spend_points(self):
        c = self.g.clest
        weights = self.build["attrs"]
        order = [a for a, w in weights.items() for _ in range(w)]
        i = 0
        while c.points > 0:
            c.add_point(order[i % len(order)])
            i += 1

    def shop(self):
        g = self.g
        reserve = 0                    # the wild Lotus is free
        for item in self.build["weapons"]:
            if g.equipment["Clest"].get("Weapon") == item or self.c["bought_" + item]:
                continue
            if g.copper - SHOP_PRICES[item] >= reserve:
                g.copper -= SHOP_PRICES[item]
                self.copper_spent["weapons"] += SHOP_PRICES[item]
                g.equipment["Clest"]["Weapon"] = item
                self.c["bought_" + item] += 1
                self.note(f"bought {item}")
                g.clest.refresh()
            break
        for item in self.build["armor"]:
            slot = armor.ARMOR[item].slot
            if g.equipment["Clest"].get(slot) == item:
                continue
            if g.copper - SHOP_PRICES[item] >= reserve:
                g.copper -= SHOP_PRICES[item]
                self.copper_spent["armor"] += SHOP_PRICES[item]
                g.equipment["Clest"][slot] = item
                self.note(f"bought {item}")
                g.clest.refresh()
            break

    # ---- main loop
    def play(self):
        g = self.g
        end = self.days
        self.doing = "start"
        steps = 0
        while self.day < end and steps < 20000:
            steps += 1
            c, p = g.clest, g.pine
            low = [why for why, bad in (
                ("clest_hp", c.now("HP") < c.most("HP") * 0.6),
                ("pine_hp", p.now("HP") < p.most("HP") * 0.5),
                ("clest_sp", c.now("SP") < 30)) if bad]
            if low:
                for why in low:
                    self.c["rest_for_" + why] += 1
                self.rest()
            elif (g.bag.free_slots == 0 and self.day - self.last_city > 0.5) \
                    or self.day - self.last_city > 2:
                self.go_to_city()
            else:
                self.hunt()
        return self.summary()

    def summary(self):
        g = self.g
        f = self.fights
        wins = [r for r in f if r["result"] == "win"]
        by_enemy = {}
        for name in TIERS:
            rows = [r for r in f if r["enemy"] == name]
            if rows:
                by_enemy[name] = {
                    "fights": len(rows),
                    "win": round(sum(r["result"] == "win" for r in rows) / len(rows), 3),
                    "ran": sum(r["result"] == "run" for r in rows),
                    "lost": sum(r["result"] == "lose" for r in rows),
                    "rounds": round(statistics.mean(r["rounds"] for r in rows), 1),
                    "clest_hp_lost": round(statistics.mean(r["clest_hp_lost"] for r in rows), 1)}
        minutes = {k[8:]: v for k, v in self.c.items() if k.startswith("minutes_")}
        return {
            "bot": self.name, "seed": self.seed, "days": round(self.day, 2),
            "pine_level": g.pine.level, "pine_xp": lotus.state(g)["xp"],
            "attrs": dict(g.clest.attrs), "points_unspent": g.clest.points,
            "weapon": g.equipment["Clest"].get("Weapon"),
            "armor": {s: i for s, i in g.equipment["Clest"].items() if s != "Weapon"},
            "copper": g.copper, "debt": g.trader_debt,
            "copper_earned": dict(self.copper_earned),
            "copper_spent": dict(self.copper_spent),
            "fights": len(f), "wins": len(wins),
            "defeats": self.c["defeats"], "ran": self.c["ran"],
            "by_enemy": by_enemy,
            "hours": {k: round(v / 60, 1) for k, v in minutes.items()},
            "xp_by_item": dict(self.xp_by_item),
            "counters": {k: v for k, v in self.c.items() if not k.startswith("minutes_")},
            "derived": {k: round(v, 2) for k, v in g.clest.derived().items()},
            "timeline": self.timeline,
        }


def xp_pool():
    """All the XP Pine can ever get from eating (each item's value drops
    by CONSUME['step'] per repeat), and the level that buys."""
    g = new_game(1)
    total = 0
    per = {}
    for item, (kind, rarity, _) in G.ITEMS.items():
        if not lotus.consumable(item):
            continue
        t, n = 0, 0
        while True:
            x = lotus.xp_for(g, item, rarity, t)
            if x <= 0:
                break
            n += x
            t += 1
        per[item] = n
        total += n
    level, left = 1, total
    while left >= lotus.xp_to_next(level):
        left -= lotus.xp_to_next(level)
        level += 1
    return {"total": total, "max_pine_level": level,
            "max_clest_points": (level - 1) * weapons.POINTS_PER_LEVEL,
            "per_item": per}


def campaign(n_bots=5, days=14, seed=100):
    out = []
    names = list(BUILDS)
    for i in range(n_bots):
        name = names[i % len(names)]
        bot = Bot(name, BUILDS[name], seed + i, days)
        out.append(bot.play())
    return out


def print_campaign(rows):
    print(f"\n== Campaign: {len(rows)} bots, {rows[0]['days']:.0f} game days each")
    for r in rows:
        print(f"\n-- {r['bot']} (seed {r['seed']}): Pine lv{r['pine_level']}, "
              f"{r['fights']} fights, {r['wins']} wins, {r['defeats']} defeats, "
              f"{r['ran']} ran, copper {r['copper']}")
        print(f"   weapon {r['weapon']}, armor {list(r['armor'].values())}, "
              f"attrs {r['attrs']}")
        print(f"   earned {r['copper_earned']} spent {r['copper_spent']}")
        print(f"   hours {r['hours']}")
        for e, s in r["by_enemy"].items():
            print(f"   {e:14} {s}")
        print(f"   timeline {r['timeline'][:12]}")
        print(f"   counters {r['counters']}")


HEAVY = {"Greatsword", "Axe", "Spear", "Hammer"}


def use_design_sp():
    """What-if: the SP rules written in COMBAT_DESIGN.md (not what the code
    does yet). Ordinary attacks cost 3 SP (4 for heavy weapons) +/-1, and
    everyone regains 1 SP per round. Patched in memory only."""
    combat.SP_REGEN = 1

    def cost(b):
        w = b.clest.weapon.cls
        return (4 if w in HEAVY else 3) + b.rng.randint(-1, 1)

    def can_attack(self):
        return self.clest.now("SP") >= (5 if self.clest.weapon.cls in HEAVY else 4)

    original = combat.Battle.seeker_attack

    def seeker_attack(self):
        c = self.clest
        before = c.now("SP")
        dmg = original(self)
        # original took SEEKER_ATTACK_SP; refund down to the design cost
        took = before - c.now("SP")
        if took:
            c.change("SP", took - cost(self))
        return dmg

    combat.Battle.can_attack = can_attack
    combat.Battle.seeker_attack = seeker_attack


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("part", nargs="?", default="all",
                    choices=["all", "matrix", "campaign"])
    ap.add_argument("--fights", type=int, default=1000)
    ap.add_argument("--bots", type=int, default=5)
    ap.add_argument("--days", type=float, default=14)
    ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--json")
    ap.add_argument("--sp", choices=["code", "design"], default="code",
                    help="design: try COMBAT_DESIGN.md's SP rules in memory "
                         "(attacks 3-4 SP, +1 SP per round). Files untouched.")
    a = ap.parse_args(argv)
    if a.sp == "design":
        use_design_sp()
    result = {"sp": a.sp}
    if a.part in ("all", "matrix"):
        result["matrix"] = matrix(a.fights)
        print_matrix(result["matrix"])
    if a.part in ("all", "campaign"):
        result["campaign"] = campaign(a.bots, a.days, a.seed)
        print_campaign(result["campaign"])
    pool = xp_pool()
    result["xp_pool"] = pool
    print(f"\n== XP pool: {pool['total']} XP in the whole game -> Pine level "
          f"{pool['max_pine_level']} max, {pool['max_clest_points']} points for Clest")
    if a.json:
        with open(a.json, "w") as fh:
            json.dump(result, fh, indent=1, default=str)
    sys.stdout.flush()
    os._exit(0)          # the game's clock/sound threads would keep us alive


if __name__ == "__main__":
    main()
