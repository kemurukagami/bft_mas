"""E3 (DECISIONS DEC-94): how planning time grows with the agent pool, the task pool and the regions,
on agents around real cities, against two naive matching rules.

For each batch (`gen_hubs.build`): derive regions from the agents' locations at a width limit (the
package's `bft-mas regions` code), parse, plan with the planner's defaults (search auto, which is the
bounded search at these sizes; a 30 s solver limit; accept_feasible off), and time each stage. Then
run two naive matching rules on the same snapshot and time them:

  cheapest-anywhere  for each task in ID order, the n agents with the lowest compute price;
  cheapest-in-region the n agents with the lowest compute price within one region, for the region
                     that gives the lowest cost.

Both are the first E2's rules (X23) with one change: agents whose own quoted run time exceeds the
time left to the deadline are skipped, which any matcher that reads quotes would do. As in the first
E2 they use the planner's leader choice and cost estimator (`ProtocolEstimators.choose`), take agents
with free slots only, and leave a task unserved if their committee still misses the deadline. Their
cost is compared with the planner's on the tasks both serve (the redesigned E2, `e2_plans.py`, also
plans the served tasks again, DEC-95). The redesigned E2 uses `naive` as its compute-only and
co-located rules.

Regions are derived on a copy of the batch with one task (`gen_hubs.derive_network`): only agents
define regions and links, so the result is the same, and the clustering is timed without the tool's
validating parse of every quote.

Usage: python e3_scaling.py OUT.csv AGENTS,TASK_PERCENT,DISTRIBUTION,WIDTH_KM,SEED[,SLOTS] ...
(DISTRIBUTION is even or uneven; SLOTS the free slots drawn per agent, LOW-HIGH, default 1-2, of HIGH
slots; DEC-141 runs 2-3.) Run alone on the machine; keep each run under five minutes (CLAUDE.md).
"""
import csv
import os
import platform
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_hubs import build, derive_network                                    # noqa: E402

from bft_mas.application import plan                                    # noqa: E402
from bft_mas.domain import Mode, committee_size                         # noqa: E402
from bft_mas.estimators import ProtocolEstimators                       # noqa: E402
from bft_mas.interfaces.scenario import parse_scenario                  # noqa: E402
from bft_mas.optimization.scip import ScipSolver                        # noqa: E402
from bft_mas.policies import eligibility_reason, remaining_microseconds  # noqa: E402

RULES = ("cheapest-anywhere", "cheapest-in-region")
FIELDS = (["agents", "task_percent", "tasks", "distribution", "width_km", "seed",
           "regions", "single_agent_regions", "largest_region_agents", "possible_committees", "pool",
           "search", "status", "reason", "solver_status", "tie_break", "gap", "planned_cost", "exact_cost",
           "build_s", "cluster_s", "parse_s", "generate_s", "solve_s", "validate_s", "plan_s", "total_s"]
          + [f"{rule}_{k}" for rule in RULES for k in ("s", "served", "unserved_reasons", "common",
                                                        "planned_cost", "ours_planned_cost")]
          + ["slots", "load_1min", "host"])


def naive(snapshot, rule):
    """{task_id: (Estimate, members)} for the tasks a rule serves, and {task_id: reason} for the rest."""
    est = ProtocolEstimators(snapshot)
    free = {a.agent_id: a.available_slots for a in snapshot.agents}
    quotes = {(q.task_id, q.agent_id): q for q in snapshot.quotes}
    chosen, reasons = {}, {}
    for task in sorted(snapshot.tasks, key=lambda t: t.task_id):
        left = remaining_microseconds(task, snapshot)
        best, why = None, set()
        for mode in sorted(task.allowed_modes):
            mode = Mode(mode)
            n = committee_size(mode, task.fault_tolerance)
            pool = []
            for a in snapshot.agents:
                q = quotes.get((task.task_id, a.agent_id))
                if free[a.agent_id] > 0 and eligibility_reason(a, task, mode, snapshot, q) is None \
                        and q.execution_ms * 1000 <= left:
                    pool.append(a)
            pool.sort(key=lambda a: (quotes[task.task_id, a.agent_id].compute_cost, a.agent_id))
            if rule == "cheapest-anywhere":
                groups = [pool[:n]] if len(pool) >= n else []
            else:
                by_region = {}
                for a in pool:
                    by_region.setdefault(a.region, []).append(a)
                groups = [g[:n] for _, g in sorted(by_region.items()) if len(g) >= n]
            if not groups:
                why.add("TOO_FEW_AGENTS")
            for group in groups:
                members = tuple(sorted(a.agent_id for a in group))
                e, r = est.choose(task, members, mode)
                if e is None:
                    why.update(r)
                    continue
                key = (e.total_cost, str(mode), members)
                if best is None or key < best[0]:
                    best = (key, e, members)
        if best is None:
            reasons[task.task_id] = "+".join(sorted(why))
            continue
        _, e, members = best
        for m in members:
            free[m] -= 1
        chosen[task.task_id] = (e, members)
    return chosen, reasons


def run(agents, percent, distribution, width, seed, slots=(1, 2)):
    row = {"agents": agents, "task_percent": percent, "distribution": distribution, "width_km": width, "seed": seed,
           "slots": f"{slots[0]}-{slots[1]}",
           "load_1min": round(os.getloadavg()[0], 2), "host": platform.node()}
    t = time.perf_counter(); data = build(agents, percent / 100, distribution, seed, slots); row["build_s"] = time.perf_counter() - t
    t = time.perf_counter(); network = derive_network(data, width); row["cluster_s"] = time.perf_counter() - t
    data = dict(data, network=network)
    t = time.perf_counter(); snapshot = parse_scenario(data); row["parse_s"] = time.perf_counter() - t
    t = time.perf_counter(); result = plan(snapshot, ScipSolver()); row["plan_s"] = time.perf_counter() - t
    row["generate_s"] = result.generation.duration_ms / 1000
    row["solve_s"] = result.solver.duration_ms / 1000 if result.solver else 0.0
    row["validate_s"] = row["plan_s"] - row["generate_s"] - row["solve_s"]
    row["total_s"] = row["parse_s"] + row["plan_s"]
    sizes = Counter(a.region for a in snapshot.agents)
    ours = {c.task_id: c for c in result.solver.plan.selected} if result.accepted else {}
    row.update(
        tasks=len(snapshot.tasks), regions=len(snapshot.network.regions),
        single_agent_regions=sum(1 for v in sizes.values() if v == 1), largest_region_agents=max(sizes.values()),
        possible_committees=f"{result.generation.estimated_groups:.4e}",
        pool=sum(len(r.candidates) for r in result.generation.reports),
        search="exact" if result.generation.candidate_search_complete else "bounded",
        status=result.planning_status, reason=result.reason or "",
        solver_status=result.solver.status if result.solver else "",
        tie_break=(result.solver.tie_break or "") if result.solver else "",
        gap="" if not result.solver or result.solver.gap is None else f"{result.solver.gap:.6f}",
        planned_cost=sum(c.total_cost for c in ours.values()) if ours else "",
        exact_cost=sum(c.actual_total_cost for c in ours.values()) if ours else "")
    for rule in RULES:
        t = time.perf_counter(); chosen, reasons = naive(snapshot, rule); row[f"{rule}_s"] = time.perf_counter() - t
        common = [k for k in chosen if k in ours]
        row.update({f"{rule}_served": len(chosen),
                    f"{rule}_unserved_reasons": ";".join(f"{k}={v}" for k, v in sorted(Counter(reasons.values()).items())),
                    f"{rule}_common": len(common),
                    f"{rule}_planned_cost": sum(chosen[k][0].total_cost for k in common),
                    f"{rule}_ours_planned_cost": sum(ours[k].total_cost for k in common)})
    for k, v in row.items():
        if k.endswith("_s") and isinstance(v, float):
            row[k] = round(v, 3)
    return row


def main():
    out, cases = sys.argv[1], sys.argv[2:]
    warm = build(10, 0.2, "even", 99)                                     # imports, SCIP load
    plan(parse_scenario(dict(warm, network=derive_network(warm, 150))), ScipSolver())
    new = not os.path.exists(out)
    with open(out, "a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        if new:
            writer.writeheader()
        for case in cases:
            agents, percent, distribution, width, seed, *rest = case.split(",")
            slots = tuple(int(x) for x in rest[0].split("-")) if rest else (1, 2)
            row = run(int(agents), int(percent), distribution, int(width), int(seed), slots)
            writer.writerow(row)
            fh.flush()
            print(f"{case}: {row['status']} regions {row['regions']} plan {row['total_s']:.1f}s "
                  f"(generate {row['generate_s']:.1f}, solve {row['solve_s']:.1f}) cluster {row['cluster_s']:.2f}s; "
                  f"rules {row['cheapest-anywhere_s']:.2f}s/{row['cheapest-in-region_s']:.2f}s", flush=True)


if __name__ == "__main__":
    main()
