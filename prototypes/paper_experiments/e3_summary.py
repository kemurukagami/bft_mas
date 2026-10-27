"""E3 (DECISIONS DEC-94): the numbers recorded in DESIGN.md §7, X25, from results/e3_hubs.csv and
results/e3_brute.csv.

Usage: python e3_summary.py RESULTS_DIR
"""
import csv
import math
import os
import statistics as st
import sys
from collections import Counter, defaultdict

RULES = ("cheapest-anywhere", "cheapest-in-region")
YEAR = 365.25 * 86400


def rows_of(path):
    rows = list(csv.DictReader(open(path)))
    for r in rows:
        for k, v in r.items():
            try:
                r[k] = int(v)
            except ValueError:
                try:
                    r[k] = float(v)
                except ValueError:
                    pass
    return rows


def rng(values, fmt="{:.1f}"):
    values = list(values)
    return f"{fmt.format(st.median(values))} ({fmt.format(min(values))}–{fmt.format(max(values))})"


def slope(xs, ys):
    lx, ly = [math.log(x) for x in xs], [math.log(y) for y in ys]
    mx, my = st.mean(lx), st.mean(ly)
    return sum((a - mx) * (b - my) for a, b in zip(lx, ly)) / sum((a - mx) ** 2 for a in lx)


def main():
    results = sys.argv[1]
    rows = rows_of(os.path.join(results, "e3_hubs.csv"))
    brute = rows_of(os.path.join(results, "e3_brute.csv"))
    sizes = sorted({r["agents"] for r in rows})
    shares = sorted({r["task_percent"] for r in rows})
    widths = sorted({r["width_km"] for r in rows})
    print(f"{len(rows)} batches; load {min(r['load_1min'] for r in rows)}–{max(r['load_1min'] for r in rows)}")
    print("statuses", Counter((r["status"], r["reason"]) for r in rows))
    print("solver at its limit:", [(r["agents"], r["task_percent"], r["distribution"], r["width_km"], r["seed"],
                                    r["status"], r["tie_break"], r["solve_s"]) for r in rows if r["solve_s"] >= 29.9
                                   or r["tie_break"] == "INCOMPLETE"])

    print("\n1. Planning time (parse + plan), median (range) of 6 runs (2 distributions x 3 seeds), 150 km")
    for a in sizes:
        cells = [rng(r["total_s"] for r in rows if r["agents"] == a and r["task_percent"] == s and r["width_km"] == 150)
                 for s in shares]
        print(f"  {a:>5}: " + " | ".join(f"{s}%: {c}" for s, c in zip(shares, cells)))
    base = [r for r in rows if r["width_km"] == 150]
    print(f"  slope of log time on log quotes (agents x tasks), 150 km: {slope([r['agents'] * r['tasks'] for r in base], [r['total_s'] for r in base]):.2f}")
    for s in shares:
        pts = [r for r in base if r["task_percent"] == s]
        print(f"  slope on log agents at {s}% tasks: {slope([r['agents'] for r in pts], [r['total_s'] for r in pts]):.2f}")
    every = [r for r in rows]
    print(f"  slope on log quotes, all widths: {slope([r['agents'] * r['tasks'] for r in every], [r['total_s'] for r in every]):.2f}")

    print("\n2. Even against uneven: median over cells of (uneven median / even median), by width")
    for w in widths:
        ratios = []
        for a in sizes:
            for s in shares:
                e = [r["total_s"] for r in rows if (r["agents"], r["task_percent"], r["width_km"], r["distribution"]) == (a, s, w, "even")]
                u = [r["total_s"] for r in rows if (r["agents"], r["task_percent"], r["width_km"], r["distribution"]) == (a, s, w, "uneven")]
                if e and u:
                    ratios.append(st.median(u) / st.median(e))
        print(f"  {w:>5} km: {rng(ratios, '{:.2f}')}")
    for d in ("even", "uneven"):
        for a in sizes:
            reg = [r["regions"] for r in rows if r["distribution"] == d and r["agents"] == a]
            print(f"  regions, {d}, {a} agents: by width", {w: f"{min(x['regions'] for x in rows if x['distribution'] == d and x['agents'] == a and x['width_km'] == w)}–{max(x['regions'] for x in rows if x['distribution'] == d and x['agents'] == a and x['width_km'] == w)}" for w in widths
                                                            if any(x['distribution'] == d and x['agents'] == a and x['width_km'] == w for x in rows)},
                  "single-agent regions max", max(r["single_agent_regions"] for r in rows if r["distribution"] == d and r["agents"] == a))

    print("\n3. Width: regions and time at each pool size, 30% tasks, median (range) of 6 runs")
    for a in sizes:
        for w in widths:
            pts = [r for r in rows if r["agents"] == a and r["task_percent"] == 30 and r["width_km"] == w]
            if not pts:                       # the extended grid (DEC-100) varies the width at 1,000 agents only
                continue
            print(f"  {a:>5} agents, {w:>5} km: regions {min(r['regions'] for r in pts)}–{max(r['regions'] for r in pts)}, "
                  f"time {rng(r['total_s'] for r in pts)}, pool {rng((r['pool'] for r in pts), '{:.0f}')}, "
                  f"cluster {rng((r['cluster_s'] for r in pts), '{:.2f}')}")

    print("\n4. Stages at 1,000 agents and 30% tasks, mean s")
    for w in widths:
        pts = [r for r in rows if r["agents"] == 1000 and r["task_percent"] == 30 and r["width_km"] == w]
        print(f"  {w:>5} km: " + ", ".join(f"{k} {st.mean(r[k] for r in pts):.2f}" for k in
                                         ("cluster_s", "parse_s", "generate_s", "solve_s", "validate_s", "total_s")))

    print("\n5. Naive rules on the main grid")
    for rule in RULES:
        served = [r[f"{rule}_served"] / r["tasks"] for r in rows]
        print(f"  {rule}: tasks served {100 * st.mean(served):.1f}% mean; batches with every task served "
              f"{sum(r[f'{rule}_served'] == r['tasks'] for r in rows)} of {len(rows)}")
        for a in sizes:
            pts = [r for r in rows if r["agents"] == a]
            sv = [100 * r[f"{rule}_served"] / r["tasks"] for r in pts]
            cost = [r[f"{rule}_planned_cost"] / r[f"{rule}_ours_planned_cost"] for r in pts if r[f"{rule}_common"]]
            full = [r[f"{rule}_planned_cost"] / r["planned_cost"] for r in pts
                    if r[f"{rule}_served"] == r["tasks"] and r["status"] == "PLANNED"]
            speed = [r["plan_s"] / r[f"{rule}_s"] for r in pts]          # both from the parsed batch (DEC-95)
            reasons = Counter()
            for r in pts:
                for part in str(r[f"{rule}_unserved_reasons"]).split(";"):
                    if part and "=" in part:
                        k, v = part.split("=")
                        reasons[k] += int(v)
            print(f"    {a:>5}: served {rng(sv, '{:.0f}')}%, cost/planner on common tasks {rng(cost, '{:.3f}')}, "
                  f"when all served {rng(full, '{:.3f}') if full else '-'} ({len(full)} batches), "
                  f"planner time / rule time {rng(speed, '{:.1f}')}, reasons {dict(reasons)}")
        for w in widths:
            pts = [r for r in rows if r["width_km"] == w]
            sv = [100 * r[f"{rule}_served"] / r["tasks"] for r in pts]
            cost = [r[f"{rule}_planned_cost"] / r[f"{rule}_ours_planned_cost"] for r in pts if r[f"{rule}_common"]]
            print(f"    {w:>5} km: served {rng(sv, '{:.0f}')}%, cost/planner on common tasks {rng(cost, '{:.3f}')}")

    print("\n6. Brute force (small batches, 20% tasks, 150 km)")
    print("  statuses:", Counter((r["exact_status"], r["exact_reason"]) for r in brute),
          Counter((r["bounded_status"], r["bounded_reason"]) for r in brute))
    done = [r for r in brute if r["exact_status"] == "PLANNED"]
    built = [r for r in done if r["exact_generate_s"] > 0.5]
    rate = sum(r["possible_committees"] for r in built) / sum(r["exact_generate_s"] for r in built)
    print(f"  pool building rate: {rate:,.0f} committees per second ({len(built)} batches over 0.5 s); "
          f"per batch {rng((r['possible_committees'] / r['exact_generate_s'] for r in built), '{:,.0f}')}")
    for a in sorted({r["agents"] for r in brute}):
        pts = [r for r in brute if r["agents"] == a]
        ok = [r for r in pts if r["exact_status"] == "PLANNED"]
        line = (f"  {a:>3} agents, {pts[0]['tasks']} tasks: committees {rng((r['possible_committees'] for r in pts), '{:,.0f}')}; "
                f"exact planned {len(ok)}/{len(pts)}")
        if ok:
            gaps = [r["bounded_planned_cost"] / r["exact_planned_cost"] for r in ok if r["bounded_status"] == "PLANNED"]
            line += (f", exact time {rng((r['exact_plan_s'] for r in ok), '{:.2f}')} s, bounded time "
                     f"{rng((r['bounded_plan_s'] for r in pts), '{:.3f}')} s, bounded/optimum {rng(gaps, '{:.3f}')}, "
                     f"optimal {sum(abs(g - 1) < 1e-12 for g in gaps)}/{len(gaps)}")
        print(line)
    gaps = [r["bounded_planned_cost"] / r["exact_planned_cost"] for r in done if r["bounded_status"] == "PLANNED"]
    print(f"  bounded against optimum, all: optimal {sum(abs(g - 1) < 1e-12 for g in gaps)} of {len(gaps)}, "
          f"mean {st.mean(gaps):.4f}, worst {max(gaps):.4f}")
    not_planned = [r for r in done if r["bounded_status"] != "PLANNED"]
    print(f"  bounded not planned where exact planned: {len(not_planned)}")
    for rule in RULES:
        pts = [r for r in done if r[f"{rule}_served"]]
        ratio = [r[f"{rule}_planned_cost"] / r[f"{rule}_optimum_same_tasks"] for r in pts]
        served = [r[f"{rule}_served"] / r["tasks"] for r in done]
        below = sum(x < 1 for x in ratio)
        full = [r[f"{rule}_planned_cost"] / r["exact_planned_cost"] for r in done if r[f"{rule}_served"] == r["tasks"]]
        print(f"  {rule}: served {100 * st.mean(served):.0f}% of tasks, all in {sum(r[f'{rule}_served'] == r['tasks'] for r in done)} "
              f"of {len(done)}; cost/optimum on its tasks {rng(ratio, '{:.3f}')}, below 1 in {below}; "
              f"when all served {rng(full, '{:.3f}') if full else '-'}")
    print("\n7. Brute force extrapolated to the main grid (pool building only, a lower bound)")
    for a in sizes:
        pts = [r for r in rows if r["agents"] == a]
        lo, hi = min(r["possible_committees"] for r in pts), max(r["possible_committees"] for r in pts)
        print(f"  {a:>5} agents: {lo:.1e} to {hi:.1e} committees -> {lo / rate / 86400:,.1f} days to "
              f"{hi / rate / YEAR:,.3g} years")


if __name__ == "__main__":
    main()
