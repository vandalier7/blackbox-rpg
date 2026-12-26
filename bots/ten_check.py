"""Staff TEN efficiency study. See launchers/_ten_check.bat.
Done, and can't be run again: there are no staves any more (2026-12-26)."""
import csv
import json

import battle_check as bc
import hybrid_check as hc
import progression_check as pc


def plan():
    jobs, rows = {}, []
    for points in (15, 30, 45, 60):
        labels = [bc.BOSS]
        if points in (30, 60):
            labels.append(bc.DUMMY)
        for label in labels:
            # Keep the previous hybrid allocation fixed and add a zero-TEN control.
            split, _ = pc.investment("Staff", points, "proportional", "proposed")
            for allocation in ((points, 0, 0, 0), split, (0, 0, 0, points)):
                bru, dex, _, ten = allocation
                keys = []
                for efficiency in (100, 60):
                    gain = (105 * (bru + dex) * 100 + 120 * ten * efficiency) / 10000
                    spec = allocation, gain
                    key = json.dumps(("Staff", spec, label))
                    jobs[key] = ("Staff", label, spec)
                    keys.append(key)
                rows.append((points, label, bru, dex, ten, *keys))
    return jobs, rows


def report(rows, saved):
    lines = [
        "STAFF | TEN efficiency 100% vs 60% | 100 seeds 42-141 | Pine waits",
        "Starting ATK 23. BRU and DEX x1.05. Added TEN x1.20 vs x0.72. Max SP and RES unchanged per build.",
        "Pairs show full / reduced efficiency. Boss change in percentage points, rounds on wins only.",
        "DPR is damage per round against Immortal Grass over 100 rounds. SP spent is per battle.",
    ]
    records = []
    previous = None
    for points, label, bru, dex, ten, full, reduced in rows:
        dummy = label == bc.DUMMY
        a, b = saved[full], saved[reduced]
        if (points, label) != previous:
            previous = points, label
            lines.extend(["", f"+{points} | {label}",
                          "BRU DEX TEN MaxSP  RES     ATK pair       " +
                          ("DPR pair       Change" if dummy else "Win pair       Change   Win rounds") +
                          "     SP spent pair"])
        line = f"{bru:3} {dex:3} {ten:3} {a['SP']:5.0f} {a['RES']:4.1f} {a['ATK']:7.2f}/{b['ATK']:6.2f}"
        if dummy:
            line += f" {a['dpr']:7.2f}/{b['dpr']:6.2f} {b['dpr']-a['dpr']:+8.2f}"
        else:
            times = [f"{r['victory']:.2f}" if r["win"] else "--" for r in (a, b)]
            line += (f" {a['win']:7.1%}/{b['win']:6.1%} {100*(b['win']-a['win']):+6.1f}pp"
                     f" {times[0]:>6}/{times[1]:>5}")
        lines.append(line + f" {a['sp']:7.2f}/{b['sp']:6.2f}")
        for efficiency, result in ((100, a), (60, b)):
            row = dict(points=points, encounter=label, BRU=bru, DEX=dex, TEN=ten, max_sp=result["SP"], efficiency_pct=efficiency)
            for field in ("RES", "ATK", "win", "victory", "dpr", "sp", "clest", "pine", "timeouts"):
                row["sp_spent" if field == "sp" else field] = None if dummy and field in ("win", "victory") else result.get(field)
            records.append(row)
    for ext in ("csv", "txt"):
        path = bc.RESULTS / ("ten_check." + ext)
        temp = path.with_suffix("." + ext + ".tmp")
        with temp.open("w", encoding="utf-8", newline="") as out:
            if ext == "csv":
                writer = csv.DictWriter(out, fieldnames=list(records[0]))
                writer.writeheader()
                writer.writerows(records)
            else:
                out.write("\n".join(lines) + "\n")
        temp.replace(path)
        print(f"Saved {path}")


if __name__ == "__main__":
    hc.run_study(__doc__, "ten_check", ("hybrid_check",), plan, report)
