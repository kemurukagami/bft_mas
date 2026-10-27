"""E3 (DECISIONS DEC-94): the planner's bounded search against brute-force enumeration, on small
batches of `gen_hubs.build`.

Brute force is the planner's exact mode (`search: exact`): it builds every possible committee of every
task (each with its cheapest leader that meets the deadline), and SCIP chooses among all of them, so its
plan is the true optimum of the batch. The bounded search (`search: bounded`) is what the planner uses
at scale. Both run on the same snapshot, apart from the two config fields, with the default 30 s solver
limit. The exact mode is given a generation limit of `LIMIT` committees, so a batch with more ends
`GENERATION_LIMIT` at once, before building anything; that keeps every run within the 5-minute rule.

For each batch: the number of possible committees (the preflight count), and for each method its
status, plan cost (planned and exact), time to build the pool, solve time, and total planning time;
and for each naive rule of `e3_scaling.py`, its time, tasks served, cost, and the optimum's cost on the
same tasks.
The exact mode's committees per second of pool building give the rate used to extrapolate brute force
to the large batches of `e3_scaling.py`.

Usage: python e3_brute.py OUT.csv AGENTS,TASK_PERCENT,DISTRIBUTION,WIDTH_KM,SEED ...
Run alone on the machine; keep each run under five minutes (CLAUDE.md).
"""
import csv
import os
import platform
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_hubs import build, derive_network                              # noqa: E402
from e3_scaling import RULES, naive                                     # noqa: E402

from bft_mas.application import plan                                    # noqa: E402
from bft_mas.interfaces.scenario import parse_scenario                  # noqa: E402
from bft_mas.optimization.scip import ScipSolver                        # noqa: E402

LIMIT = 500_000
FIELDS = (["agents", "task_percent", "tasks", "distribution", "width_km", "seed", "regions", "possible_committees"]
          + [f"{m}_{k}" for m in ("bounded", "exact") for k in ("status", "reason", "solver_status", "pool",
                                                                  "planned_cost", "exact_cost", "generate_s",
                                                                  "solve_s", "plan_s")]
          + [f"{rule}_{k}" for rule in RULES for k in ("s", "served", "planned_cost", "optimum_same_tasks")]
          + ["load_1min", "host"])


def run_method(data, search, row):
    config = dict(data["config"], search=search)
    if search == "exact":
        config["generation_limit"] = LIMIT
    snapshot = parse_scenario(dict(data, config=config))
    t = time.perf_counter(); result = plan(snapshot, ScipSolver()); seconds = time.perf_counter() - t
    chosen = result.solver.plan.selected if result.accepted else ()
    row.update({f"{search}_status": result.planning_status, f"{search}_reason": result.reason or "",
                f"{search}_solver_status": result.solver.status if result.solver else "",
                f"{search}_pool": sum(len(r.candidates) for r in result.generation.reports),
                f"{search}_planned_cost": sum(c.total_cost for c in chosen) if chosen else "",
                f"{search}_exact_cost": sum(c.actual_total_cost for c in chosen) if chosen else "",
                f"{search}_generate_s": round(result.generation.duration_ms / 1000, 3),
                f"{search}_solve_s": round(result.solver.duration_ms / 1000, 3) if result.solver else 0.0,
                f"{search}_plan_s": round(seconds, 3)})
    return snapshot, result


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
            agents, percent, distribution, width, seed = case.split(",")
            agents, percent, width, seed = int(agents), int(percent), int(width), int(seed)
            data = build(agents, percent / 100, distribution, seed)
            data = dict(data, network=derive_network(data, width))
            row = {"agents": agents, "task_percent": percent, "tasks": len(data["tasks"]), "distribution": distribution,
                   "width_km": width, "seed": seed, "load_1min": round(os.getloadavg()[0], 2), "host": platform.node()}
            snapshot, result = run_method(data, "bounded", row)
            row.update(regions=len(snapshot.network.regions),
                       possible_committees=result.generation.estimated_groups)
            _, exact = run_method(data, "exact", row)
            optimum = {c.task_id: c.total_cost for c in exact.solver.plan.selected} if exact.accepted else {}
            for rule in RULES:
                t = time.perf_counter(); chosen, _ = naive(snapshot, rule); seconds = time.perf_counter() - t
                row.update({f"{rule}_s": round(seconds, 3), f"{rule}_served": len(chosen),
                            f"{rule}_planned_cost": sum(e.total_cost for e, _ in chosen.values()),
                            f"{rule}_optimum_same_tasks": sum(optimum[k] for k in chosen) if optimum else ""})
            writer.writerow(row)
            fh.flush()
            print(f"{case}: {row['possible_committees']:,} committees; bounded {row['bounded_status']} "
                  f"{row['bounded_planned_cost']} in {row['bounded_plan_s']}s; exact {row['exact_status']} "
                  f"{row['exact_planned_cost']} in {row['exact_plan_s']}s", flush=True)


if __name__ == "__main__":
    main()
