"""X25's extension (2026-10-26): how planning time grows with the agents, from e3_scaling.py's CSV rows.

For each task share, a least-squares fit of log10(total_s) on log10(agents) over single batches at 150 km, for
100-2,000, 100-500 and 500-2,000 agents: time grows as agents to the power `slope`, given with its 95% confidence
interval. Also the medians per size and share, and the stage medians per size. Standard library only.

    timeout 300 python prototypes/paper_experiments/e3_growth.py prototypes/paper_experiments/results/e3_hubs_more.csv
"""

import csv
import math
import statistics as st
import sys


def t975(df):
    """The t distribution's 97.5% point (Cornish-Fisher expansion; within 1e-4 from 20 degrees of freedom)."""
    z = 1.959964
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def fit(points):
    xs = [math.log10(a) for a, _ in points]
    ys = [math.log10(t) for _, t in points]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    intercept = my - slope * mx
    residual = sum((y - intercept - slope * x) ** 2 for x, y in zip(xs, ys))
    half = t975(n - 2) * math.sqrt(residual / (n - 2) / sxx)
    return slope, slope - half, slope + half, n


def main():
    rows = [r for path in sys.argv[1:] for r in csv.DictReader(open(path))]
    w150 = [r for r in rows if r["width_km"] == "150"]
    print(f"{len(rows)} batches, {len(w150)} at 150 km; statuses {sorted({r['status'] for r in rows})}")
    print("slope of log time on log agents (95% interval, batches):")
    for share in sorted({int(r["task_percent"]) for r in w150}):
        mine = [(int(r["agents"]), float(r["total_s"])) for r in w150 if int(r["task_percent"]) == share]
        cells = []
        for lo, hi in ((100, 2000), (100, 500), (500, 2000)):
            b, l, h, n = fit([(a, t) for a, t in mine if lo <= a <= hi])
            cells.append(f"{lo}-{hi}: {b:.2f} ({l:.2f}-{h:.2f}, {n})")
        print(f"  tasks {share}%: " + "; ".join(cells))
    sizes = sorted({int(r["agents"]) for r in w150})
    print("median total_s by size and share:")
    for a in sizes:
        print(f"  {a:>5}: " + "  ".join(f"{share}% {st.median(float(r['total_s']) for r in w150 if int(r['agents']) == a and int(r['task_percent']) == share):6.2f}"
                                        for share in (10, 20, 30)))
    print("stage medians by size (all shares):")
    for a in sizes:
        mine = [r for r in w150 if int(r["agents"]) == a]
        print(f"  {a:>5}: " + "  ".join(f"{k.removesuffix('_s')} {st.median(float(r[k]) for r in mine):.2f}"
                                        for k in ("cluster_s", "parse_s", "generate_s", "solve_s", "validate_s", "total_s")))
    print("1,000 agents, tasks 30%, by width (mean total_s, regions):")
    for w in sorted({int(r["width_km"]) for r in rows if r["agents"] == "1000"}):
        mine = [r for r in rows if r["agents"] == "1000" and int(r["width_km"]) == w and r["task_percent"] == "30"]
        regions = sorted({int(r["regions"]) for r in mine})
        print(f"  {w:>5} km: {st.mean(float(r['total_s']) for r in mine):6.1f} s, regions {regions[0]}-{regions[-1]}, {len(mine)} batches")
    load = [float(r["load_1min"]) for r in rows]
    print(f"load average {min(load):.1f}-{max(load):.1f}")


if __name__ == "__main__":
    main()
