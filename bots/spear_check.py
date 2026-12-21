"""Compare two Spear scaling formulas at +30, keeping the builds fixed."""
import argparse
import json
import sqlite3
from contextlib import closing

import battle_check as bc
import progression_check as pc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    bc.worker_options(parser)
    args = parser.parse_args()
    if not 1 <= args.workers <= 61:
        parser.error("--workers must be between 1 and 61")
    args.seed, args.trials = 42, 100
    run = bc.fingerprint(args)
    jobs = {}
    rows = []

    def add(name, weapon, spec):
        job = weapon, bc.BOSS, spec
        # Same cell identity as progression_check, including the exact allocation.
        key = json.dumps((weapon, spec, bc.BOSS))
        jobs[key] = job
        rows.append((name, spec[0], key))

    add("Sword reference", "Sword", pc.investment("Sword", 30, "primary", "proposed"))
    for build in pc.BUILDS:
        old = pc.investment("Spear", 30, build, "proposed")
        allocation = old[0]
        bru, dex, _, _ = allocation
        add(build + " old", "Spear", old)
        add(build + " new", "Spear", (allocation, (105*bru + 110*dex)/100))

    saved = {}
    bc.RESULTS.mkdir(exist_ok=True)
    bc.CHECKPOINTS.mkdir(exist_ok=True)
    source = bc.CHECKPOINTS / "progression_check.sqlite3"
    if source.is_file():
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
            for key in jobs:
                row = db.execute("SELECT result FROM cells WHERE run=? AND cell=?", (run,key)).fetchone()
                if row:
                    saved[key] = json.loads(row[0])

    with closing(sqlite3.connect(bc.CHECKPOINTS / "spear_check.sqlite3")) as db:
        db.execute("CREATE TABLE IF NOT EXISTS cells(run TEXT, cell TEXT, result TEXT, PRIMARY KEY(run,cell))")
        saved.update({k:json.loads(v) for k,v in db.execute(
            "SELECT cell,result FROM cells WHERE run=?", (run,)) if k in jobs})
        pending = {k:v for k,v in jobs.items() if k not in saved}
        workers = min(args.workers, len(pending))
        print(f"{len(saved)}/{len(jobs)} cached | {len(pending)*args.trials} battles remaining | {workers} workers", flush=True)
        if pending:
            with bc.ProcessPoolExecutor(max_workers=workers, initializer=pc.init_worker) as pool:
                for key, result in bc.complete_cells(pool, pending, args, len(saved), len(jobs)):
                    with db:
                        db.execute("INSERT OR REPLACE INTO cells VALUES (?,?,?)", (run,key,json.dumps(result)))
                    saved[key] = result

    lines = [
        "SPEAR +30 | Flower Overgrowth | 100 seeds (42-141) | Pine waits",
        "ALL starting stats. Old BRU/DEX 0.40/0.75, new 1.05/1.10. Sword BRU 1.20.",
        "Win rounds average victories only. Damage and SP average all attempts.",
        "Delta gives the change in win rate in percentage points for the same build.",
        "",
        "Build                 BRU DEX    ATK    Wins   Delta  Win rounds  Damage     SP",
    ]
    for name, allocation, key in rows:
        r = saved[key]
        if name.endswith(" old"):
            baseline = r["win"]
        delta = f'{100*(r["win"]-baseline):+.1f}' if name.endswith(" new") else "--"
        victory = f'{r["victory"]:.2f}' if r["win"] else "--"
        lines.append(f'{name:21} {allocation[0]:3} {allocation[1]:3} {r["ATK"]:6.2f} {r["win"]:7.1%}'
                     f' {delta:>7} {victory:>11} {r["damage"]:7.2f} {r["sp"]:6.2f}')
    report = "\n".join(lines) + "\n"
    print(report)
    (bc.RESULTS / "spear_check.txt").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
