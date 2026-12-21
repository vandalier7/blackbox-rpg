"""Common scaling study. Run launchers/_progression_check.bat."""
import argparse
from collections import Counter
import csv
import json

import sqlite3
from statistics import fmean

import battle_check as bc


ATTRS = ("BRU", "DEX", "VIT", "TEN")
# Coefficients in hundredths. Barehanded remains an independent control.
COEFF = {
    "Sword": (120,0,0,0), "Greatsword": (140,0,0,0), "Axe": (140,0,0,0),
    "Hammer": (100,0,50,0), "Spear": (40,75,0,0), "Dagger": (20,90,0,0),
    "Dual Blades": (50,75,0,0), "Bow": (0,150,0,0), "Staff": (15,15,0,100),
    "Barehanded": (100,0,0,0),
}
POINTS = (0, 15, 30, 45, 60)
BUILDS = ("primary", "proportional")
ARMS = ("uniform", "proposed")
LABELS = (*bc.REGULAR, bc.BOSS, bc.DUMMY)
original_configure = bc.configure


def investment(w, points, build, arm):
    weights = COEFF[w]
    total = sum(weights)
    if build == "primary":
        allocation = [0]*4
        allocation[weights.index(max(weights))] = points
    else:
        allocation = [points*v//total for v in weights]
        order = sorted(range(4), key=lambda i: -(points*weights[i] % total))
        for i in order[:points-sum(allocation)]:
            allocation[i] += 1
    budget = 125 if arm == "uniform" and w != "Barehanded" else total
    gain = sum(a*v for a,v in zip(allocation, weights))*budget/(100*total)
    assert sum(allocation) == points and 0 < total <= 150
    return tuple(allocation), gain


def configure(b, w, spec):
    # Apply ALL before spending points. Keep flat secondary stats at their starting
    # values while retaining HP/SP, defense, resistance and combat modifier changes.
    allocation, gain = spec
    c = b.clest
    original_configure(b, w, "ALL")
    base = c.derived
    start = base()
    for key, amount in zip(ATTRS, allocation):
        c.attrs[key] += amount
    target = {k: start[k] for k in ("ATK","SPD","ACC","EVA")}
    target["ATK"] += gain
    invested = base()
    offsets = {k: v-invested[k] for k,v in target.items()}

    def derived(*args, **kwargs):
        values = base(*args, **kwargs)
        for k, delta in offsets.items():
            values[k] += delta
        return values

    c.derived = derived
    c.refresh(fill=True)
    actual = c.derived()
    for k, v in target.items():
        if abs(actual[k]-v) > 1e-7:
            raise ValueError((w, spec, k, v, actual[k]))
    return Counter(actual)


def reports(data, args):
    lines = [
        f"COMMON SCALING | {len(data)}/5 stages complete | {args.trials} seeds from {args.seed}",
        "ALL starting stats, including Hammer ACC 92 and Spear ATK 24. No attribute growth for SPD/ACC/EVA.",
        "Uniform scales each equipped coefficient vector to sum to 1.25. Proposed uses the budgets below.",
        "Primary invests all points in the largest coefficient. Proportional splits by coefficient with largest remainders.",
        "HP, SP, DEF and RES grow normally. Barehanded stays BRU x1. Identical cells share results.",
        "Same enemies at every stage. Pine waits. Clest attacks the fastest living target or defends when low on SP.",
        "Score vs uniform Sword at the same investment and build. Delta = proposed minus uniform.",
        "Six regular matchups, equal weight. Victory costs: rounds 40%, HP lost 35%, SP spent 15%, 1+round CV 10%.",
        "Each component = 200*reference/(reference+cost). No wins = --. Worst is minimum regular win rate.",
        "Boss and immortal Grass excluded from score. DPR = 100-round immortal damage per round.",
        "Once regular fights reach one hit, use boss results and DPR to assess continued growth.",
    ]
    rows = []
    for points, stage in data.items():
        for build in BUILDS:
            reference = stage[build, "uniform"]
            lines.extend(["", f"+{points} | {build}",
                          "Weapon          BRU DEX VIT TEN Budget   ATK-U   ATK-P Score-U Score-P   Delta  Worst   Boss   DPR-U   DPR-P"])
            for w in bc.WEAPONS:
                tables = [stage[build, arm] for arm in ARMS]
                scores = [bc.average_score(t, reference, w) for t in tables]
                u, p = tables
                allocation, _ = investment(w, points, build, "proposed")
                worst = min(p[k][w]["win"] for k in bc.REGULAR)
                lines.append(f"{w:14} " + " ".join(f"{n:3}" for n in allocation)
                             + f" {sum(COEFF[w])/100:6.2f} {u[bc.G][w]['ATK']:7.2f} {p[bc.G][w]['ATK']:7.2f}"
                             + " " + " ".join(f"{bc.number(x):>7}" for x in (*scores, bc.delta(scores[1], scores[0])))
                             + f" {worst:6.1%} {p[bc.BOSS][w]['win']:6.1%} {u[bc.DUMMY][w]['dpr']:7.2f} {p[bc.DUMMY][w]['dpr']:7.2f}")
                for arm, table, overall in zip(ARMS, tables, scores):
                    for k in LABELS:
                        result = table[k][w]
                        row = dict(points=points, build=build, arm=arm, weapon=w, encounter=k,
                                   trials=args.trials, seed=args.seed, overall=overall,
                                   budget=1.25 if arm=="uniform" and w!="Barehanded" else sum(COEFF[w])/100,
                                   match=bc.score(result, reference[k]["Sword"]) if k in bc.REGULAR else None)
                        row.update(zip(ATTRS, allocation))
                        row.update({key: result.get(key) for key in (*bc.FIELDS,"EVA","HP","SP","DEF","RES")})
                        if k == bc.DUMMY:
                            row["win"] = None
                        rows.append(row)
    for ext in ("csv", "txt"):
        path = bc.RESULTS / ("progression_check."+ext)
        temp = path.with_suffix("."+ext+".tmp")
        with temp.open("w", encoding="utf-8", newline="") as out:
            if ext == "csv":
                writer = csv.DictWriter(out, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            else:
                out.write("\n".join(lines)+"\n")
        try:
            temp.replace(path)
        except PermissionError:
            print(f"Report locked. Latest copy at {temp}", flush=True)


def init_worker():
    # Windows starts fresh interpreters for each worker.
    bc.configure = configure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=int, default=100)
    parser.add_argument("--seed", type=int, default=42)
    bc.worker_options(parser)
    args = parser.parse_args()
    if not 1 <= args.workers <= 61:
        parser.error("--workers must be between 1 and 61")
    if args.trials < 1:
        parser.error("--trials must be positive")
    plans = {(n,b,a,w): investment(w,n,b,a) for n in POINTS for b in BUILDS for a in ARMS for w in bc.WEAPONS}
    total = len({(w,spec) for (_,_,_,w),spec in plans.items()})*len(LABELS)
    run = bc.fingerprint(args)
    bc.RESULTS.mkdir(exist_ok=True)
    bc.CHECKPOINTS.mkdir(exist_ok=True)
    db = sqlite3.connect(bc.CHECKPOINTS / "progression_check.sqlite3")
    db.execute("CREATE TABLE IF NOT EXISTS cells(run TEXT, cell TEXT, result TEXT, PRIMARY KEY(run,cell))")
    saved = {k: Counter(json.loads(v)) for k,v in db.execute("SELECT cell,result FROM cells WHERE run=?", (run,))}
    print(f"{total*args.trials:,} battles | {len(saved)}/{total} cells saved | relaunch to resume", flush=True)
    data = {}
    print(f"{args.workers} workers", flush=True)
    with bc.ProcessPoolExecutor(max_workers=args.workers, initializer=init_worker) as pool:
        for n in POINTS:
            jobs = {}
            keys = {}
            for build in BUILDS:
                for arm in ARMS:
                    for w in bc.WEAPONS:
                        spec = plans[n,build,arm,w]
                        for label in LABELS:
                            key = json.dumps((w,spec,label))
                            keys[build,arm,label,w] = key
                            if key not in saved:
                                jobs[key] = (w,label,spec)
            print(f"+{n} points | {len(jobs)} pending", flush=True)
            for key, result in bc.complete_cells(pool, jobs, args, len(saved), total):
                with db:
                    db.execute("INSERT OR REPLACE INTO cells VALUES (?,?,?)",
                               (run,key,json.dumps(result)))
                saved[key] = result
            data[n] = {
                (build,arm): {label: {w: saved[keys[build,arm,label,w]] for w in bc.WEAPONS}
                              for label in LABELS}
                for build in BUILDS for arm in ARMS
            }
            if jobs or n == POINTS[-1]:
                reports(data,args)
    db.close()
    print("Finished progression_check.txt and progression_check.csv")


if __name__ == "__main__":
    main()
