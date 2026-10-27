"""E2 (DECISIONS DEC-95): the plan's total cost and the time to make it, for the planner and simpler
ways of choosing committee members, on the same batches, as the agent and task pools grow.

Batches come from E3's generator (`gen_hubs.build`): agents around 20 real cities with uneven (Zipf)
weights, running E1's ten models, quoted from the catalog, regions clustered at `WIDTH_KM` (one region
per city). Agents get `SLOTS` free slots, more than in E3, so that a batch with half as many tasks as
agents still fits. Each batch is built once; then every link's message price is multiplied by each of
`FACTORS`, so the batches at the three factors differ in nothing else.

Methods, each timed from the same parsed batch:

  planner       the planner with its defaults (search auto, which is the bounded search at these
                sizes; a 30 s solver limit; accept_feasible off), including validation;
  greedy        the planner's own greedy plan (`Search.greedy`: least flexible task first, each task's
                cheapest committee within the slots left), without the solver; its committees are
                priced by the planner's estimator;
  compute-only  for each task in ID order, the n agents with the lowest compute price, wherever they
                are (E3's "cheapest anywhere");
  co-located    the n agents with the lowest compute price within one region, for the region that
                gives the lowest cost (E3's "cheapest in one region").

The two rules are `e3_scaling.naive`: they skip agents whose own quoted run time exceeds the time left
to the deadline, use the planner's leader choice and cost estimator, take agents with a free slot only,
and leave a task unserved if its committee still misses the deadline. One row per method: tasks
served, cost (planned and exact, split into compute and messages), the capacity-free lower bound on the
same tasks (each task's cheapest committee, which the planner's per-task search finds exactly),
regions per committee, and seconds.

A method that leaves tasks unserved frees the slots those tasks would have taken, so its cost cannot
be compared with the planner's full plan restricted to the same tasks: that plan had to fit every task.
The planner is therefore run again on the batch reduced to the tasks the method served, with the same
agents and slots (`replan_*`); a method that serves every task is compared with the full plan. The full
plan's cost on the same tasks is kept too (`full_plan_same_tasks`), to show how much the simpler
comparison of E3 and of the first E2 favors a method that drops tasks.

Usage: python e2_plans.py OUT.csv AGENTS,TASKS,SEED ...
Run alone on the machine; keep each run under five minutes (CLAUDE.md).
"""
import csv
import os
import platform
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_hubs import build, derive_network, scale_messages                  # noqa: E402
from e3_scaling import naive                                                # noqa: E402

from bft_mas.application import plan                                        # noqa: E402
from bft_mas.candidates.bounded import Search                               # noqa: E402
from bft_mas.domain import Mode, committee_size                             # noqa: E402
from bft_mas.estimators import ProtocolEstimators                           # noqa: E402
from bft_mas.interfaces.scenario import parse_scenario                      # noqa: E402
from bft_mas.optimization.scip import ScipSolver                            # noqa: E402
from bft_mas.policies import eligibility_reason                             # noqa: E402

DISTRIBUTION = "uneven"
WIDTH_KM = 150
SLOTS = (2, 3)                       # free slots drawn from 2 to 3; capacity 3
FACTORS = (1, 10, 100)
RULES = {"compute-only": "cheapest-anywhere", "co-located": "cheapest-in-region"}
METHODS = ("planner", "greedy", *RULES)
FIELDS = ["agents", "tasks", "seed", "distribution", "width_km", "slots", "message_factor", "regions",
          "slot_load", "possible_committees", "pool", "method", "status", "reason", "solver_status",
          "served", "unserved_reasons", "planned_cost", "exact_cost", "compute_cost", "message_cost",
          "planner_same_tasks", "replan_status", "replan_s", "full_plan_same_tasks",
          "lower_bound_same_tasks", "mean_regions_per_committee",
          "share_multi_region", "seconds", "generate_s", "solve_s", "build_s", "cluster_s", "parse_s",
          "load_1min", "host"]


def greedy(snapshot):
    """The planner's greedy plan alone: ({task_id: (Estimate, members)}, {task_id: reason})."""
    est = ProtocolEstimators(snapshot)
    pools = {(task.task_id, mode): tuple(a.agent_id for a in snapshot.agents
                                         if eligibility_reason(a, task, mode, snapshot,
                                                               est.quotes.get((task.task_id, a.agent_id))) is None)
             for task in snapshot.tasks for mode in task.allowed_modes}
    search = Search(snapshot, est.quotes, pools)
    found = search.greedy()
    if found is None:
        return {}, {task.task_id: "NO_GREEDY_PLAN" for task in snapshot.tasks}
    tasks = {task.task_id: task for task in snapshot.tasks}
    chosen, reasons = {}, {}
    for task_id, (mode, members) in found.items():
        ids = tuple(sorted(search.ids[i] for i in members))
        e, why = est.choose(tasks[task_id], ids, Mode(mode))
        if e is None:
            reasons[task_id] = "+".join(sorted(why))
        else:
            chosen[task_id] = (e, ids)
    return chosen, reasons


def replan(data, served, cache):
    """The planner on `data` reduced to the tasks in `served`: (status, cost or "", seconds)."""
    key = frozenset(served)
    if key not in cache:
        reduced = dict(data, tasks=[t for t in data["tasks"] if t["task_id"] in key],
                       quotes=[q for q in data["quotes"] if q["task_id"] in key])
        t = time.perf_counter(); result = plan(parse_scenario(reduced), ScipSolver()); seconds = time.perf_counter() - t
        cost = sum(c.total_cost for c in result.solver.plan.selected) if result.accepted else ""
        cache[key] = (result.planning_status, cost, round(seconds, 3))
    return cache[key]


def score(row, snapshot, chosen, ours, bound, data=None, cache=None):
    """Cost and spread of {task_id: (estimate-like, members)}; with `data`, against the planner on the
    same tasks (the full plan if every task is served, else a new plan for the served tasks)."""
    region = {a.agent_id: a.region for a in snapshot.agents}
    spans = [len({region[m] for m in members}) for _, members in chosen.values()]
    row.update(served=len(chosen),
               planned_cost=sum(e.total_cost for e, _ in chosen.values()),
               exact_cost=sum(e.actual_total_cost for e, _ in chosen.values()),
               compute_cost=sum(e.compute_cost for e, _ in chosen.values()),
               message_cost=sum(e.communication_cost for e, _ in chosen.values()),
               lower_bound_same_tasks=sum(bound[k] for k in chosen if k in bound),
               mean_regions_per_committee=round(sum(spans) / len(spans), 4) if spans else "",
               share_multi_region=round(sum(s > 1 for s in spans) / len(spans), 4) if spans else "")
    if not ours or not chosen:
        return
    row["full_plan_same_tasks"] = sum(ours[k].total_cost for k in chosen)
    if len(chosen) == len(ours):
        row.update(planner_same_tasks=row["full_plan_same_tasks"], replan_status="FULL_PLAN", replan_s=0.0)
    elif data is not None:
        status, cost, seconds = replan(data, chosen, cache)
        row.update(planner_same_tasks=cost, replan_status=status, replan_s=seconds)


def run(agents, tasks, seed, slots=SLOTS, factors=FACTORS):
    """One row per (factor, method) for one batch."""
    base = {"agents": agents, "tasks": tasks, "seed": seed, "distribution": DISTRIBUTION, "width_km": WIDTH_KM,
            "slots": f"{slots[0]}-{slots[1]}", "host": platform.node()}
    t = time.perf_counter(); data = build(agents, tasks / agents, DISTRIBUTION, seed, slots)
    base["build_s"] = round(time.perf_counter() - t, 3)
    assert len(data["tasks"]) == tasks
    t = time.perf_counter(); network = derive_network(data, WIDTH_KM)
    base["cluster_s"] = round(time.perf_counter() - t, 3)
    rows = []
    for factor in factors:
        scaled = dict(data, network=scale_messages(network, factor))
        t = time.perf_counter(); snapshot = parse_scenario(scaled); parse_s = round(time.perf_counter() - t, 3)
        cache = {}
        demand = sum(committee_size(Mode(next(iter(task.allowed_modes))), task.fault_tolerance) for task in snapshot.tasks)
        batch = dict(base, message_factor=factor, regions=len(snapshot.network.regions), parse_s=parse_s,
                     slot_load=round(demand / sum(a.available_slots for a in snapshot.agents), 4),
                     load_1min=round(os.getloadavg()[0], 2))

        t = time.perf_counter(); result = plan(snapshot, ScipSolver()); seconds = time.perf_counter() - t
        ours = {c.task_id: c for c in result.solver.plan.selected} if result.accepted else {}
        bound = {r.task_id: min(c.total_cost for c in r.candidates) for r in result.generation.reports if r.candidates}
        batch.update(possible_committees=f"{result.generation.estimated_groups:.4e}",
                     pool=sum(len(r.candidates) for r in result.generation.reports))
        row = dict(batch, method="planner", status=result.planning_status, reason=result.reason or "",
                   solver_status=result.solver.status if result.solver else "", unserved_reasons="",
                   seconds=round(seconds, 3), generate_s=round(result.generation.duration_ms / 1000, 3),
                   solve_s=round(result.solver.duration_ms / 1000, 3) if result.solver else 0.0)
        score(row, snapshot, {k: (c, c.members) for k, c in ours.items()}, ours, bound)
        rows.append(row)

        t = time.perf_counter(); chosen, reasons = greedy(snapshot); seconds = time.perf_counter() - t
        row = dict(batch, method="greedy", seconds=round(seconds, 3),
                   unserved_reasons=";".join(f"{k}={v}" for k, v in sorted(Counter(reasons.values()).items())))
        score(row, snapshot, chosen, ours, bound, scaled, cache)
        rows.append(row)

        for name, rule in RULES.items():
            t = time.perf_counter(); chosen, reasons = naive(snapshot, rule); seconds = time.perf_counter() - t
            row = dict(batch, method=name, seconds=round(seconds, 3),
                       unserved_reasons=";".join(f"{k}={v}" for k, v in sorted(Counter(reasons.values()).items())))
            score(row, snapshot, chosen, ours, bound, scaled, cache)
            rows.append(row)
    return rows


def main():
    out, cases = sys.argv[1], sys.argv[2:]
    warm = build(10, 0.2, "even", 99)                                     # imports, SCIP load
    plan(parse_scenario(dict(warm, network=derive_network(warm, WIDTH_KM))), ScipSolver())
    new = not os.path.exists(out)
    with open(out, "a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        if new:
            writer.writeheader()
        for case in cases:
            agents, tasks, seed = (int(v) for v in case.split(","))
            for row in run(agents, tasks, seed):
                writer.writerow(row)
                fh.flush()
                if row["method"] == "co-located":
                    print(f"{case} x{row['message_factor']}: done", flush=True)
                elif row["method"] == "planner":
                    print(f"{case} x{row['message_factor']}: planner {row['status']} {row['planned_cost']} in "
                          f"{row['seconds']}s (parse {row['parse_s']}s, load {row['slot_load']})", flush=True)


if __name__ == "__main__":
    main()
