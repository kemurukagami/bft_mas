"""E2 (DECISIONS DEC-95): the numbers recorded in DESIGN.md §7, X26, from results/e2_plans.csv.

Usage: python e2_summary.py RESULTS_DIR
"""
import csv
import os
import statistics as st
import sys
from collections import Counter

METHODS = ("planner", "greedy", "compute-only", "co-located")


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


def rng(values, fmt="{:.3f}"):
    values = list(values)
    if not values:
        return "-"
    return f"{fmt.format(st.median(values))} ({fmt.format(min(values))}–{fmt.format(max(values))})"


def main():
    rows = rows_of(os.path.join(sys.argv[1], "e2_plans.csv"))
    cells = sorted({(r["agents"], r["tasks"]) for r in rows})
    factors = sorted({r["message_factor"] for r in rows})
    planner = [r for r in rows if r["method"] == "planner"]
    print(f"{len(planner)} planner runs ({len(planner) // len(factors)} batches x {len(factors)} factors); "
          f"seeds {sorted({r['seed'] for r in rows})}; load {min(r['load_1min'] for r in rows)}–{max(r['load_1min'] for r in rows)}")
    print("planner statuses", Counter((r["status"], r["reason"], r["solver_status"]) for r in planner))
    print("solver at its limit:", [(r["agents"], r["tasks"], r["seed"], r["message_factor"], r["solve_s"])
                                   for r in planner if r["solve_s"] >= 29.9])
    print("re-plan statuses", Counter(r["replan_status"] for r in rows if r["method"] != "planner"))
    print("regions", Counter(r["regions"] for r in planner))
    for a, t in cells:
        pts = [r for r in planner if (r["agents"], r["tasks"]) == (a, t)]
        print(f"  {a:>5} agents {t:>4} tasks: slot load {rng((r['slot_load'] for r in pts), '{:.2f}')}, "
              f"possible committees {min(r['possible_committees'] for r in pts):.1e}–{max(r['possible_committees'] for r in pts):.1e}, "
              f"pool {rng((r['pool'] for r in pts), '{:.0f}')}")

    print("\n1. Tasks served, % (median (range) over seeds and factors)")
    for m in METHODS:
        print(f"  {m:12} " + " | ".join(f"{a}/{t}: {rng((100 * r['served'] / r['tasks'] for r in rows if r['method'] == m and (r['agents'], r['tasks']) == (a, t)), '{:.0f}')}"
                                       for a, t in cells))
        reasons = Counter()
        for r in rows:
            if r["method"] == m:
                for part in str(r["unserved_reasons"]).split(";"):
                    if "=" in part:
                        k, v = part.split("=")
                        reasons[k] += int(v)
        print(f"  {'':12} unserved reasons {dict(reasons)}; batches with every task served "
              f"{sum(r['served'] == r['tasks'] for r in rows if r['method'] == m)} of {len(planner)}")

    print("\n2. Cost / planner on the same tasks (re-planned when tasks are dropped), median (range) over 5 seeds")
    for f in factors:
        print(f"  message factor {f}")
        for m in METHODS[1:]:
            line = []
            for a, t in cells:
                pts = [r for r in rows if r["method"] == m and (r["agents"], r["tasks"], r["message_factor"]) == (a, t, f)
                       and r["planner_same_tasks"] != ""]
                line.append(f"{a}/{t}: {rng(r['planned_cost'] / r['planner_same_tasks'] for r in pts)}")
            print(f"    {m:12} " + " | ".join(line))
        for m in METHODS[1:]:
            pts = [r for r in rows if r["method"] == m and r["message_factor"] == f and r["planner_same_tasks"] != ""]
            ratios = [r["planned_cost"] / r["planner_same_tasks"] for r in pts]
            print(f"    {m:12} all cells: {rng(ratios)}; mean {st.mean(ratios):.4f}; below 1 in "
                  f"{sum(x < 1 - 1e-12 for x in ratios)} of {len(ratios)}, equal in {sum(abs(x - 1) < 1e-12 for x in ratios)}")

    print("\n3. The simpler comparison (the full plan's cost on the same tasks) against the re-planned one, rules only")
    for f in factors:
        for m in ("compute-only", "co-located"):
            pts = [r for r in rows if r["method"] == m and r["message_factor"] == f and r["replan_status"] not in ("", "FULL_PLAN")]
            if pts:
                print(f"  x{f} {m:12} {len(pts)} batches with dropped tasks: vs full plan {rng(r['planned_cost'] / r['full_plan_same_tasks'] for r in pts)}, "
                      f"vs re-plan {rng(r['planned_cost'] / r['planner_same_tasks'] for r in pts if r['planner_same_tasks'] != '')}")

    print("\n4. Message share of cost, median (range) over all batches")
    for f in factors:
        print(f"  x{f}: " + " | ".join(f"{m} {rng((100 * r['message_cost'] / r['planned_cost'] for r in rows if r['method'] == m and r['message_factor'] == f and r['planned_cost']), '{:.1f}')}%"
                                       for m in METHODS))

    print("\n5. Regions per committee and share of committees over more than one region, median (range)")
    for f in factors:
        print(f"  x{f}: " + " | ".join(f"{m} {rng((r['mean_regions_per_committee'] for r in rows if r['method'] == m and r['message_factor'] == f and r['mean_regions_per_committee'] != ''), '{:.2f}')}"
                                       f" / {rng((100 * r['share_multi_region'] for r in rows if r['method'] == m and r['message_factor'] == f and r['share_multi_region'] != ''), '{:.0f}')}%"
                                       for m in METHODS))

    print("\n6. Time to plan from the parsed batch, s, median (range) over seeds and factors")
    for a, t in cells:
        pts = [r for r in rows if (r["agents"], r["tasks"]) == (a, t)]
        line = " | ".join(f"{m} {rng((r['seconds'] for r in pts if r['method'] == m), '{:.2f}')}" for m in METHODS)
        p = [r for r in pts if r["method"] == "planner"]
        print(f"  {a:>5}/{t:<4} {line} | parse {rng((r['parse_s'] for r in p), '{:.2f}')}, "
              f"generate {rng((r['generate_s'] for r in p), '{:.2f}')}, solve {rng((r['solve_s'] for r in p), '{:.2f}')}")
    for m in METHODS[1:]:
        ratio = []
        for r in planner:
            other = next(x for x in rows if x["method"] == m and all(x[k] == r[k] for k in ("agents", "tasks", "seed", "message_factor")))
            ratio.append(r["seconds"] / other["seconds"])
        print(f"  planner time / {m} time: {rng(ratio, '{:.1f}')}")
    for f in factors:
        print(f"  planner time at x{f}: " + ", ".join(f"{a}/{t} {rng((r['seconds'] for r in planner if (r['agents'], r['tasks'], r['message_factor']) == (a, t, f)), '{:.2f}')}" for a, t in cells))

    print("\n7. Greedy against the planner (same tasks: both serve all when greedy finds a plan)")
    g = [r for r in rows if r["method"] == "greedy" and r["planner_same_tasks"] != ""]
    gap = [r["planned_cost"] / r["planner_same_tasks"] - 1 for r in g]
    print(f"  SCIP improved on the greedy plan in {sum(x > 1e-12 for x in gap)} of {len(gap)} batches; "
          f"by {rng((100 * x for x in gap if x > 1e-12), '{:.2f}')}% where it did; greedy cheaper in {sum(x < -1e-12 for x in gap)}")
    for f in factors:
        pts = [r["planned_cost"] / r["planner_same_tasks"] - 1 for r in g if r["message_factor"] == f]
        print(f"  x{f}: improved in {sum(x > 1e-12 for x in pts)} of {len(pts)}, mean {100 * st.mean(pts):.3f}%, max {100 * max(pts):.2f}%")

    print("\n8. Planner against the capacity-free lower bound (each task's cheapest committee), median (range)")
    for f in factors:
        print(f"  x{f}: " + " | ".join(f"{a}/{t}: {rng((r['planned_cost'] / r['lower_bound_same_tasks'] for r in planner if (r['agents'], r['tasks'], r['message_factor']) == (a, t, f)), '{:.2f}')}"
                                       for a, t in cells))

    print("\n9. Exact costs: method / planner on the same tasks (served-everything batches only)")
    for f in factors:
        for m in METHODS[1:]:
            pts = []
            for r in rows:
                if r["method"] == m and r["message_factor"] == f and r["served"] == r["tasks"]:
                    p = next(x for x in planner if all(x[k] == r[k] for k in ("agents", "tasks", "seed", "message_factor")))
                    if p["exact_cost"]:
                        pts.append(r["exact_cost"] / p["exact_cost"])
            print(f"  x{f} {m:12} {rng(pts)} ({len(pts)} batches)")


if __name__ == "__main__":
    main()
