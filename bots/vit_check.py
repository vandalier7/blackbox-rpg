"""Hammer VIT efficiency study. See launchers/_vit_check.bat."""
import csv
import json

import battle_check as bc
import hybrid_check as hc


def plan():
    jobs, rows = {}, []
    for points in (15, 30, 45, 60):
        labels = [bc.BOSS]
        if points in (30, 60):
            labels.append(bc.DUMMY)
        for label in labels:
            for vit in (0, points // 3, points):
                bru = points - vit
                keys = []
                for efficiency in (100, 60):
                    # Apply the multiplier only to added VIT's offensive contribution.
                    gain = (135 * bru * 100 + 115 * vit * efficiency) / 10000
                    spec = (bru, 0, vit, 0), gain
                    key = json.dumps(("Hammer", spec, label))
                    jobs[key] = ("Hammer", label, spec)
                    keys.append(key)
                rows.append((points, label, bru, vit, *keys))
    return jobs, rows


def report(rows, saved):
    lines = [
        "HAMMER | VIT efficiency 100% vs 60% | 100 seeds 42-141 | Pine waits",
        "Starting ATK 38. Added BRU x1.35. Added VIT x1.15 vs x0.69. HP and DEF unchanged per build.",
        "Pairs show full / reduced efficiency. Boss change in percentage points, rounds on wins only.",
        "DPR is damage per round against Immortal Grass over 100 rounds. SP is per battle.",
    ]
    records = []
    previous = None
    for points, label, bru, vit, full, reduced in rows:
        dummy = label == bc.DUMMY
        a, b = saved[full], saved[reduced]
        if (points, label) != previous:
            previous = points, label
            lines.extend(["", f"+{points} | {label}",
                          "BRU VIT   HP  DEF     ATK pair       " +
                          ("DPR pair       Change" if dummy else "Win pair       Change   Win rounds") +
                          "     SP pair"])
        line = f"{bru:3} {vit:3} {a['HP']:4.0f} {a['DEF']:4.1f} {a['ATK']:7.2f}/{b['ATK']:6.2f}"
        if dummy:
            line += f" {a['dpr']:7.2f}/{b['dpr']:6.2f} {b['dpr']-a['dpr']:+8.2f}"
        else:
            times = [f"{r['victory']:.2f}" if r["win"] else "--" for r in (a, b)]
            line += (f" {a['win']:7.1%}/{b['win']:6.1%} {100*(b['win']-a['win']):+6.1f}pp"
                     f" {times[0]:>6}/{times[1]:>5}")
        lines.append(line + f" {a['sp']:7.2f}/{b['sp']:6.2f}")
        for efficiency, result in ((100, a), (60, b)):
            row = dict(points=points, encounter=label, BRU=bru, VIT=vit, efficiency_pct=efficiency)
            for field in ("HP", "DEF", "ATK", "win", "victory", "dpr", "sp", "clest", "pine", "timeouts"):
                row[field] = None if dummy and field in ("win", "victory") else result.get(field)
            records.append(row)
    for ext in ("csv", "txt"):
        path = bc.RESULTS / ("vit_check." + ext)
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
    hc.run_study(__doc__, "vit_check", ("hybrid_check",), plan, report)
