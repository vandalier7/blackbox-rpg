"""Compare shared bonus scaling with the previous proposed Common coefficients."""
import argparse
import csv
import json
import sqlite3
from contextlib import closing

import battle_check as bc
import progression_check as pc

# Hundredths in BRU, DEX, VIT, TEN order. Single-stat controls stay unchanged.
BONUS = {
    "Hammer": (135, 0, 115, 0),
    "Spear": (105, 110, 0, 0),
    "Dagger": (102, 108, 0, 0),
    "Dual Blades": (110, 115, 0, 0),
    "Staff": (105, 105, 0, 120),
}


def plan():
    jobs, rows = {}, []
    for points in (15, 30, 45, 60):
        labels = [bc.BOSS, "Mixed"]
        if points in (30, 60):
            labels.append(bc.DUMMY)
        for label in labels:
            for weapon in bc.WEAPONS:
                coeff = BONUS.get(weapon, pc.COEFF[weapon])
                assert sum(x-100 for x in coeff if x) == sum(pc.COEFF[weapon])-100
                for build in (pc.BUILDS if weapon in BONUS else ("primary",)):
                    old = pc.investment(weapon, points, build, "proposed")
                    allocation = old[0]
                    gain = sum(a*c for a,c in zip(allocation, coeff))/100
                    keys = []
                    for spec in (old, (allocation, gain)):
                        key = json.dumps((weapon, spec, label))
                        jobs[key] = (weapon, label, spec)
                        keys.append(key)
                    rows.append((points, label, weapon, build, allocation, *keys))
    return jobs, rows


def report(rows, saved):
    lines = [
        "COMMON SCALING | ALL starting stats | 100 seeds 42-141 | Pine waits",
        "Old vs new at identical allocations. P = primary, S = split using old weights.",
        "C = unchanged control. Coefficients in BRU/DEX/VIT/TEN order.",
    ]
    for w, coeff in BONUS.items():
        lines.append(f"{w:13} " + " -> ".join("/".join(f"{v/100:.2f}" for v in arm)
                                             for arm in (pc.COEFF[w], coeff)))
    lines += ["Win changes in percentage points. Rounds average wins only.",
              "SP averages all attempts. Immortal Grass shows damage per round (DPR)."]
    records = []
    last = None
    for points, label, weapon, build, allocation, before, after in rows:
        dummy = label == bc.DUMMY
        if last != (points, label):
            last = points, label
            lines.extend(["", f"+{points} | {label}",
                          "Weapon        B   ATK old/new     " +
                          ("DPR old/new     Change" if dummy else "Wins old/new     Change   Rounds old/new") +
                          "   SP old/new"])
        a, b = saved[before], saved[after]
        tag = "C" if weapon not in BONUS else ("P" if build == "primary" else "S")
        line = f"{weapon:13} {tag} {a['ATK']:7.2f}/{b['ATK']:6.2f}  "
        if dummy:
            line += f"{a['dpr']:7.2f}/{b['dpr']:6.2f} {b['dpr']-a['dpr']:+8.2f}"
        else:
            times = [f"{r['victory']:.2f}" if r["win"] else "--" for r in (a,b)]
            line += (f"{a['win']:6.1%}/{b['win']:6.1%} {100*(b['win']-a['win']):+7.1f}pp"
                     f" {times[0]:>7}/{times[1]:>5}")
        lines.append(line + f" {a['sp']:7.2f}/{b['sp']:6.2f}")
        row = dict(points=points, encounter=label, weapon=weapon, build=tag)
        row.update(zip(pc.ATTRS, allocation))
        for arm, result in (("old",a), ("new",b)):
            for field in ("ATK","win","victory","dpr","sp","clest","pine","damage","timeouts"):
                value = result.get(field, 0)
                if (dummy and field == "win") or (field == "victory" and not result["win"]):
                    value = None
                row[arm+"_"+field] = value
        records.append(row)
    for ext in ("csv", "txt"):
        path = bc.RESULTS / ("hybrid_check."+ext)
        temp = path.with_suffix("."+ext+".tmp")
        with temp.open("w", encoding="utf-8", newline="") as out:
            if ext == "csv":
                writer = csv.DictWriter(out, fieldnames=list(records[0]))
                writer.writeheader()
                writer.writerows(records)
            else:
                out.write("\n".join(lines)+"\n")
        temp.replace(path)
        print(f"Saved {path}")


def run_study(description, study, sources, plan, report):
    parser = argparse.ArgumentParser(description=description)
    bc.worker_options(parser)
    args = parser.parse_args()
    if not 1 <= args.workers <= 61:
        parser.error("--workers must be between 1 and 61")
    args.seed, args.trials = 42, 100
    run = bc.fingerprint(args)
    jobs, rows = plan()
    bc.RESULTS.mkdir(exist_ok=True)
    bc.CHECKPOINTS.mkdir(exist_ok=True)
    saved = {}
    for name in sources:
        path = bc.CHECKPOINTS / (name+".sqlite3")
        if path.is_file():
            with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as source:
                for key, value in source.execute("SELECT cell,result FROM cells WHERE run=?", (run,)):
                    if key in jobs:
                        saved[key] = json.loads(value)
    with closing(sqlite3.connect(bc.CHECKPOINTS / (study+".sqlite3"))) as db:
        db.execute("CREATE TABLE IF NOT EXISTS cells(run TEXT, cell TEXT, result TEXT, PRIMARY KEY(run,cell))")
        for key, value in db.execute("SELECT cell,result FROM cells WHERE run=?", (run,)):
            if key in jobs:
                saved[key] = json.loads(value)
        pending = {k:v for k,v in jobs.items() if k not in saved}
        workers = min(args.workers, len(pending))
        print(f"{len(saved)}/{len(jobs)} cached | {len(pending)*args.trials:,} battles remaining | {workers} workers", flush=True)
        if len(pending)*args.trials > 10100:
            parser.error("Missing matching baselines. Stopped before exceeding the 10% budget.")
        if pending:
            with bc.ProcessPoolExecutor(max_workers=workers, initializer=pc.init_worker) as pool:
                for key, result in bc.complete_cells(pool, pending, args, len(saved), len(jobs)):
                    with db:
                        db.execute("INSERT OR REPLACE INTO cells VALUES (?,?,?)", (run,key,json.dumps(result)))
                    saved[key] = result
    report(rows, saved)


if __name__ == "__main__":
    run_study(__doc__, "hybrid_check", ("progression_check", "spear_check"), plan, report)
