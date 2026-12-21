"""Starter weapon benchmark. Run launchers/_battle_check.bat or python battle_check.py --trials 100."""
import argparse
import os
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
import hashlib
import json
import sqlite3
from collections import Counter
from pathlib import Path
from statistics import fmean, pstdev

import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = HERE / "results"
CHECKPOINTS = HERE / "checkpoints"
sys.path.insert(0, str(ROOT))

import game
import combat
from testcontent import squads, turnflow

WEAPONS = (*game.STARTING_WEAPONS, "Barehanded")
G, F, R = "Grass Sprite", "Flower Sprite", "Rock Sprite"
ENCOUNTERS = {
    G: [G], F: [F], R: [R],
    "3 Grass": [G]*3, "2 Flower": [F]*2, "Mixed": [G, F, R],
    "Flower Overgrowth": ["Flower Overgrowth"],
}
DUMMY = "Immortal Grass"
LIMIT = 100
MIN_WIN = .90
WEIGHTS = (.40, .35, .15, .10)


def monitor_hp(actor, key, counts, immortal):
    change = actor.change

    def tracked(stat, amount):
        if stat == "HP" and amount < 0:
            loss = -amount
            if not immortal:
                loss = min(loss, actor.now("HP"))
                if key == "damage":
                    counts["over"] += -amount - loss
            counts[key] += loss
            if immortal:
                return
        return change(stat, amount)

    actor.change = tracked


BOSS = "Flower Overgrowth"
REGULAR = tuple(k for k in ENCOUNTERS if k != BOSS)

# Final starting values: moderate/aggressive/extreme SPD, identity ATK, flat ACC.
TARGETS = {
    "Sword":       (7, 7, 7, 22, 103),
    "Greatsword":  (5, 4, 3, 32, 94),
    "Axe":         (6, 6, 5, 31, 88),
    "Hammer":      (4, 2, 1, 38, 92),
    "Spear":       (7, 8, 9, 24, 105),
    "Dagger":      (10, 11, 13, 16, 108),
    "Dual Blades": (9, 10, 11, 20, 95),
    "Bow":         (6, 6, 6, 29, 82),
    "Staff":       (7, 7, 7, 23, 97),
    "Barehanded":  (8, 9, 10, 10, 100),
}
PAIRS = {"SD": ("D", "T"), "SA": ("D", "H"), "DA": ("T", "H")}
CASES = {
    "A": "Live control",
    "B": "Equal SPD 7",
    "C": "Moderate SPD",
    "D": "Aggressive SPD",
    "E": "Extreme SPD",
    "D2": "D with thresholds 6/8",
    "D3": "D with thresholds 8/8",
    "D4": "D with thresholds 6/10",
    "EQ": "Equal ATK 22",
    "LO": "Live ATK -2",
    "HI": "Live ATK +2",
    "T": "Identity ATK",
    "R": "Identity ACC, live ratio",
    "F": "Live ACC, flat formula",
    "U": "Equal ACC 100, flat formula",
    "H": "Identity ACC, flat formula",
    "SD": "D + T (speed and damage)",
    "SA": "D + H (speed and accuracy)",
    "DA": "T + H (damage and accuracy)",
    "ALL": "D + T + H",
}


def configure(b, weapon, case):
    c = b.clest
    moderate, aggressive, extreme, atk, acc = TARGETS[weapon]
    base = c.derived
    start = base()
    targets = {}
    if case in ("B", "C", "E"):
        targets["SPD"] = {"B": 7, "C": moderate, "E": extreme}[case]
    if case in ("D", "D2", "D3", "D4", "SD", "SA", "ALL"):
        targets["SPD"] = aggressive
    if case in ("D2", "D3", "D4"):
        c.speed_threshold, enemy_threshold = {"D2": (6, 8), "D3": (8, 8), "D4": (6, 10)}[case]
        for enemy in b.enemies:
            enemy.speed_threshold = enemy_threshold
    if case in ("EQ", "LO", "HI", "T", "SD", "DA", "ALL"):
        targets["ATK"] = {"EQ": 22, "LO": start["ATK"]-2, "HI": start["ATK"]+2}.get(case, atk)
    if case in ("R", "U", "H", "SA", "DA", "ALL"):
        targets["ACC"] = 100 if case == "U" else acc
    # Historical experiment tables use pre-conversion speed units.
    # Case A uses live stats. ALL still overrides Hammer ACC and Spear ATK.
    from combat import SPEED_SCALE
    if "SPD" in targets:
        targets["SPD"] *= SPEED_SCALE
    if case in ("D2", "D3", "D4"):
        c.speed_threshold *= SPEED_SCALE
        for enemy in b.enemies:
            enemy.speed_threshold *= SPEED_SCALE
    # Add offsets so subsequent buffs/debuffs still apply.
    offsets = {k: v-start[k] for k, v in targets.items()}

    def derived(*args, **kwargs):
        values = base(*args, **kwargs).copy()
        for k, delta in offsets.items():
            values[k] += delta
        return values

    if offsets:
        c.derived = derived
    if case in ("F", "U", "H", "SA", "DA", "ALL"):
        original = b.hit_chance

        def flat(actor, target):
            if actor is not c:
                return original(actor, target)
            chance = max(.50, min(1., (actor.accuracy_rating-target.evasion)/100))
            chance = b.game.mods.apply("combat.hit_chance", chance,
                                       b.ctx(attacker=actor.name, defender=target.name))
            return max(0., min(1., float(chance)))

        b.hit_chance = flat
    actual = c.derived()
    for key, expected in targets.items():
        if abs(actual[key]-expected) > 1e-6:
            raise ValueError((case, weapon, key, expected, actual[key]))
    return Counter({key: actual[key] for key in ("SPD", "ATK", "ACC")})


def simulate(weapon, label, seed, case):
    dummy = label == DUMMY
    g = game.Game(seed=seed)
    if weapon != "Barehanded":
        g.equipment["Clest"]["Weapon"] = weapon
    c, p = g.clest, g.pine
    assert c.weapon.name == weapon
    names = [G] if dummy else ENCOUNTERS[label]
    # Fix each monster at its own base level, retaining normal pack scaling.
    levels = None if len(set(names)) > 1 else (combat.ENEMIES[names[0]]["level"][0],)*2
    if levels is None:
        # make_enemy clamps levels below each natural minimum without reducing base stats.
        levels = (1, 1)
    enemies = squads.make_pack(g, names, levels)
    if dummy:
        enemies[0].kit = []
    b = combat.Battle(g, enemies)
    b.say = lambda *args, **kwargs: None
    b.rng.seed(seed)
    counts = configure(b, weapon, case)
    for actor, key in [(c, "clest"), (p, "pine")]:
        monitor_hp(actor, key, counts, dummy)
    for enemy in enemies:
        monitor_hp(enemy, "damage", counts, dummy)

    play, hits = b.play_turn, b.hits

    def track_turn(actor, *args, **kwargs):
        if b._bonus_action:
            side = "C" if actor is c else "E"
            counts[side+"+"] += 1
            if not counts[side+"proc"]:
                counts[side+"proc"] = 1
                counts[side+"first"] = n
            if actor is c and b._resolution_target is not None:
                counts["bonus_attacks"] += 1
                counts["wasted"] += int(not b._resolution_target.alive)
        return play(actor, *args, **kwargs)

    def track_hit(actor, target):
        landed = hits(actor, target)
        if actor is c:
            counts["attempt"] += 1
            counts["miss"] += int(not landed)
        return landed

    def check_result():
        squads.retarget(b)
        if not c.alive:
            b.result = "lose"
        elif not any(e.alive for e in enemies):
            b.result = "win"

    b.play_turn, b.hits = track_turn, track_hit
    for n in range(1, LIMIT+1):
        bonus, b.extra = b.extra, None
        picks = [turnflow.Declaration(p, ("wait",))] if p.alive else []
        target = max((e for e in enemies if e.alive), key=lambda e: e.spd)
        counts["initiative"] += int(c.spd >= target.spd)  # stable ties favor Clest
        for _ in range(1 + (bonus is c)):
            choice = combat.ATTACK if b.can_attack() else combat.DEFEND
            d = turnflow.Declaration(c, choice, target if choice == combat.ATTACK else None)
            turnflow.price(b, d)
            c.change("SP", -d.sp)
            counts["sp"] += d.sp
            picks.append(d)
        turnflow.resolve(b, picks, bonus, check_result)
        if b.result:
            break
    if dummy and b.result:
        raise RuntimeError(f"Immortal trial ended early: {weapon}, seed {seed}, {b.result}")
    counts.update(rounds=n, win=int(b.result == "win"), timeout=int(not dummy and not b.result))
    return counts


def summarize(rows):
    wins = [r for r in rows if r["win"]]
    total = Counter()
    for row in rows:
        total.update(row)
    s = Counter({k: v/len(rows) for k, v in total.items()})
    s["miss_rate"] = total["miss"]/max(1, total["attempt"])
    s["dpr"] = total["damage"]/total["rounds"]
    s["timeouts"] = total["timeout"]
    s["initiative"] = total["initiative"]/total["rounds"]
    for side in ("C", "E"):
        if total[side+"proc"]:
            s[side+"first"] = total[side+"first"]/total[side+"proc"]
    if total["bonus_attacks"]:
        s["waste_rate"] = total["wasted"]/total["bonus_attacks"]
    if wins:
        rounds = [r["rounds"] for r in wins]
        s["victory"] = fmean(rounds)
        s["cv"] = pstdev(rounds)/s["victory"]
        s["costs"] = (s["victory"], fmean(r["clest"]+r["pine"] for r in wins),
                      fmean(r["sp"] for r in wins), 1+s["cv"])
    return s


def score(row, sword):
    if not row["win"] or not sword["win"]:
        return None
    # Symmetric, bounded comparison avoids infinite scores for zero HP loss.
    return sum(w * (200*y/(x+y) if x+y else 100)
               for w, x, y in zip(WEIGHTS, row["costs"], sword["costs"]))


def number(value):
    return "    --" if value is None else f"{value:6.1f}"



def average_score(table, reference, weapon):
    scores = [score(table[k][weapon], reference[k]["Sword"]) for k in REGULAR]
    return None if None in scores else fmean(scores)


def delta(x, y):
    return None if x is None or y is None else x-y


def write_reports(data, args):
    lines = [
        f"KEPTSOUGHT | {len(data)}/{len(CASES)} cases complete | {args.trials} seeds starting at {args.seed}",
        "Fresh Clest, basics or defend when low on SP. Pine waits. No opening advantage.",
        "Fastest living enemy targeted at declaration. Both attacks keep their declared target.",
        "Six regular fights weighted equally: Grass, Flower, Rock, 3 Grass, 2 Flower, Mixed (G/F/R level 1).",
        "Normal pack scaling. Boss and immortal Grass are separate diagnostics. Barehanded is a control.",
        "Flat = clamp(Clest ACC - enemy EVA, 50, 100)% before modifiers. Enemy accuracy unchanged.",
        "Targets are final starting stats. Live thresholds unless specified (Clest/enemy).",
        "Wins only: 40% rounds, 35% combined HP lost, 15% prepaid SP, 10% consistency (1 + round SD/mean).",
        "Component = 200 * reference cost / (reference + weapon cost), both zero = 100.",
        "Fixed uses live Sword (A). Local uses same-case Sword. Missing wins = --. CHECK if worst regular win <90%.",
        "Local 95-105 balanced, 90-110 specialist, outside review. Interpret low-win scores cautiously.",
        "Spread = max minus min local score across all nine equipped starters. Smaller means closer averages.",
        "dA/dB = fixed score change from live/equal SPD. Pair residual = pair - single1 - single2 + live.",
        "Residual measures non-additivity in score points, not statistical significance.",
        "",
        "Case  Spread  Worst   Description",
    ]
    fixed = {case: {w: average_score(t, data["A"], w) for w in WEAPONS} for case, t in data.items()}
    local = {case: {w: average_score(t, t, w) for w in WEAPONS} for case, t in data.items()}
    for case, t in data.items():
        vals = [local[case][w] for w in game.STARTING_WEAPONS]
        spread = None if None in vals else max(vals)-min(vals)
        worst = min(t[k][w]["win"] for k in REGULAR for w in game.STARTING_WEAPONS)
        lines.append(f"{case:5} {number(spread)} {worst:7.1%}   {CASES[case]}")
    lines.extend(["", "FIXED SCORES | current Sword = 100",
                  "Weapon         " + " ".join(f"{case:>6}" for case in data)])
    for w in WEAPONS:
        lines.append(f"{w:14} " + " ".join(number(fixed[case][w]) for case in data))
    lines.extend(["", "C+/E+ = average bonus turns played. Proc = fights with a bonus, First = first played round when present.",
                  "Lead = rounds with Clest ahead of all enemies in turn order, including stable ties.",
                  "Waste = fraction of played bonus attacks aimed at dead foes. Miss = misses / rolled attacks.",
                  "WinR and CV use wins. Remaining means include losses. TO = timeouts (100 rounds, count as failures).",
                  "C/P loss = HP removed before recovery. Over = lethal excess. D/R = effective damage per round.",
                  "Immortal: skill-free Grass, HP locked on both sides, SP persists, raw incoming and outgoing damage."])
    csv_rows = []
    for case, table in data.items():
        lines.extend(["", f"=== {case} | {CASES[case]} ===",
                      "Weapon           SPD    ATK    ACC  Fixed  Local     dA     dB  Resid    Win  Worst BossWin BossDmg ImmD/R  Status"])
        for w in WEAPONS:
            s = table[G][w]
            x, y = fixed[case][w], local[case][w]
            rates = [table[k][w]["win"] for k in REGULAR]
            residual = None
            if case in PAIRS:
                a, b = PAIRS[case]
                residual = delta(delta(x, fixed[a][w]), delta(fixed[b][w], fixed["A"][w]))
            stats = (s["SPD"], s["ATK"], s["ACC"], x, y, delta(x, fixed["A"][w]),
                     delta(x, fixed.get("B", {}).get(w)), residual)
            status = ("CHECK" if min(rates) < MIN_WIN else "N/A" if y is None else
                      "BALANCED" if 95 <= y <= 105 else "SPECIALIST" if 90 <= y <= 110 else "REVIEW")
            boss = table[BOSS][w]
            lines.append(f"{w:14} " + " ".join(map(number, stats)) +
                         f" {fmean(rates):6.1%} {min(rates):6.1%} {boss['win']:7.1%} {boss['damage']:7.1f}"
                         f" {table[DUMMY][w]['dpr']:6.2f}  {status}")
            for k, rows in table.items():
                r = rows[w]
                csv_rows.append(dict(case=case, description=CASES[case], weapon=w, encounter=k,
                                     trials=args.trials, seed=args.seed, fixed_overall=x, local_overall=y,
                                     pair_residual=residual, fixed_match=score(r, data["A"][k]["Sword"]) if k in REGULAR else None,
                                     **{key: r.get(key) for key in FIELDS}))
        for k, rows in table.items():
            lines.extend(["", k, "Weapon          Fixed    Win   WinR     CV  C loss  P loss     SP   Over     C+     E+   Miss  Damage    D/R  TO  Cproc  Eproc Cfirst Efirst  Waste   Lead"])
            for w, r in rows.items():
                win = "    --" if k == DUMMY else f"{r['win']:6.1%}"
                cv = f"{r['cv']:6.1%}" if r["win"] else "    --"
                waste = f"{r['waste_rate']:6.1%}" if r["bonus_attacks"] else "    --"
                match = score(r, data["A"][k]["Sword"]) if k in REGULAR else None
                lines.append(f"{w:14} {number(match)} {win} {number(r.get('victory'))} {cv} {r['clest']:7.2f} {r['pine']:7.2f}"
                             f" {r['sp']:6.1f} {r['over']:6.1f} {r['C+']:6.2f} {r['E+']:6.2f} {r['miss_rate']:6.1%}"
                             f" {r['damage']:7.1f} {r['dpr']:6.2f} {r['timeouts']:3} {r['Cproc']:6.1%} {r['Eproc']:6.1%}"
                             f" {number(r.get('Cfirst'))} {number(r.get('Efirst'))} {waste} {r['initiative']:6.1%}")
    for ext in ("txt", "csv"):
        path = RESULTS / ("battle_check."+ext)
        temp = path.with_suffix("."+ext+".tmp")
        with temp.open("w", encoding="utf-8", newline="") as out:
            if ext == "txt":
                out.write("\n".join(lines)+"\n")
            else:
                writer = csv.DictWriter(out, fieldnames=list(csv_rows[0]))
                writer.writeheader()
                writer.writerows(csv_rows)
        try:
            temp.replace(path)
        except PermissionError:
            print(f"Close {path.name} and relaunch to refresh. Latest report saved at {temp}")


FIELDS = ("SPD ATK ACC win victory cv rounds clest pine sp over C+ E+ miss_rate damage dpr "
          "timeouts Cproc Eproc Cfirst Efirst bonus_attacks wasted waste_rate initiative attempt miss").split()


def fingerprint(args):
    h = hashlib.sha256(f"{args.seed}/{args.trials}".encode())
    for p in sorted(ROOT.rglob("*.py")):
        if any(part in {".venv", "venv", "build", "dist", ".git"} for part in p.relative_to(ROOT).parts):
            continue
        h.update(str(p.relative_to(ROOT)).encode())
        h.update(p.read_bytes())
    digest = h.hexdigest()
    # Only reuse pre-parallel checkpoints for the exact matching source tree.
    aliases = HERE / "benchmark_cache_aliases.json"
    if aliases.exists():
        return json.loads(aliases.read_text(encoding="utf-8")).get(digest, digest)
    return digest


def worker_options(parser):
    default = min(8, max(1, (os.cpu_count() or 1) - 1))
    parser.add_argument("--workers", type=int, default=default,
                        help="parallel processes (default %(default)s)")


def run_cell(weapon, label, case, seed, trials):
    return summarize([simulate(weapon, label, i, case)
                      for i in range(seed, seed + trials)])


def complete_cells(pool, jobs, args, done, total):
    # Each job owns a whole seed sequence. Only the parent touches SQLite.
    pending = {pool.submit(run_cell, *job, args.seed, args.trials): key
               for key, job in jobs.items()}
    try:
        for future in as_completed(pending):
            key = pending[future]
            try:
                result = future.result()
            except Exception as exc:
                raise RuntimeError(f"Failed cell {key}") from exc
            yield key, result
            done += 1
            weapon, label, _ = jobs[key]
            print(f"[{done}/{total}] saved | {weapon} | {label}", flush=True)
    finally:
        for future in pending:
            future.cancel()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    worker_options(parser)
    args = parser.parse_args()
    if not 1 <= args.workers <= 61:
        parser.error("--workers must be between 1 and 61")
    if args.trials < 1:
        parser.error("--trials must be positive")
    key = fingerprint(args)
    RESULTS.mkdir(exist_ok=True)
    cache = CHECKPOINTS
    cache.mkdir(exist_ok=True)
    db = sqlite3.connect(cache / "battle_check.sqlite3")
    db.execute("CREATE TABLE IF NOT EXISTS cells (run TEXT, scenario TEXT, encounter TEXT, weapon TEXT, result TEXT, PRIMARY KEY(run,scenario,encounter,weapon))")
    saved = {(a,b,c): Counter(json.loads(r)) for a,b,c,r in db.execute(
        "SELECT scenario, encounter, weapon, result FROM cells WHERE run=?", (key,))}
    data = {}
    labels = (*REGULAR, BOSS, DUMMY)
    total = len(CASES)*len(labels)*len(WEAPONS)
    done = len(saved)
    print(f"{total*args.trials:,} battles | {done}/{total} cells cached | relaunch to resume", flush=True)
    print(f"{args.workers} workers", flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for case in CASES:
            jobs = {(case,k,w): (w,k,case) for k in labels for w in WEAPONS
                    if (case,k,w) not in saved}
            if jobs:
                print(f"Case {case} | {len(jobs)} pending", flush=True)
            for cell, result in complete_cells(pool, jobs, args, len(saved), total):
                with db:
                    db.execute("INSERT OR REPLACE INTO cells VALUES (?,?,?,?,?)",
                               (key, *cell, json.dumps(result)))
                saved[cell] = result
            data[case] = {k: {w: saved[case,k,w] for w in WEAPONS} for k in labels}
            if jobs or case == "ALL":
                write_reports(data, args)
    db.close()
    print("Finished battle_check.txt and battle_check.csv")


if __name__ == "__main__":
    main()
