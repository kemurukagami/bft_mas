"""The flow-based methods on E2's own batches (throwaway; not recorded).

Each batch is rebuilt exactly as `prototypes/paper_experiments/e2_plans.py` builds it (gen_hubs.build,
uneven cities, 150 km regions, 2-3 free slots, message prices x1/x10/x100), and scored with E2's own
`score` function: a method that leaves tasks unserved is compared with the planner run again on just the
tasks it served. The planner is run again in the same process, so every method's time is measured on the
same footing (record hash paid before any clock starts; the production validator inside every time); its
cost must equal the planner's cost in e2_plans.csv, which checks that the batch is the same one.

Methods:
  planner             the planner's defaults (bounded search + SCIP), as in E2
  first flow          min-cost flow without the messages between members, leaders, repair (methods.py)
  leader-region flow  the flow with each task's leader region fixed, both phases, repair (flow2.py)
  seeded ILP          SCIP over the planner's own pool plus the leader-region flow's committees; its time is
                      the planner's candidate search + the leader-region flow + this solve + validation
  strict flow         the strict flow proof (whether it proves the batch infeasible, and its time)
Every plan also passes methods.check (the test oracle), outside the timed part.

Usage: python e2_flows.py OUT.csv AGENTS TASKS SEED FACTOR      (one batch at one message factor per run)
"""
import csv
import dataclasses
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(HERE, "..", "..", "prototypes/paper_experiments"))       # this worktree's generator (average-case model, DEC-102)
from methods import as_plan, check, flow_rows, legs, repair, solve_flow, strict_proof   # noqa: E402
from flow2 import Flow2                                                                 # noqa: E402
from gen_hubs import build, derive_network, scale_messages                              # noqa: E402
from e2_plans import DISTRIBUTION, SLOTS, WIDTH_KM, score                               # noqa: E402
import pyscipopt                                                                        # noqa: E402,F401

from bft_mas.application import plan                                                    # noqa: E402
from bft_mas.candidates import _candidate                                               # noqa: E402
from bft_mas.domain import Mode                                                         # noqa: E402
from bft_mas.estimators import ProtocolEstimators                                       # noqa: E402
from bft_mas.interfaces.scenario import parse_scenario                                  # noqa: E402
from bft_mas.optimization.scip import ScipSolver                                        # noqa: E402
from bft_mas.optimization.validator import validate_plan                                # noqa: E402

E2_CSV = os.path.join(HERE, "..", "..", "prototypes/paper_experiments/results/avg_e2_plans.csv")       # the new E2 run (X29)
FIELDS = ["agents", "tasks", "seed", "message_factor", "method", "status", "detail", "served", "planned_cost",
          "exact_cost", "compute_cost", "message_cost", "planner_same_tasks", "replan_status",
          "full_plan_same_tasks", "lower_bound_same_tasks", "mean_regions_per_committee", "share_multi_region",
          "seconds", "parts", "e2_planner_cost", "load_1min"]
now = time.perf_counter


def e2_planner_cost(agents, tasks, seed, factor):
    for r in csv.DictReader(open(E2_CSV)):
        if (r["method"] == "planner" and int(r["agents"]) == agents and int(r["tasks"]) == tasks
                and int(r["seed"]) == seed and int(r["message_factor"]) == factor):
            return int(r["planned_cost"]) if r["planned_cost"] else None
    raise KeyError((agents, tasks, seed, factor))


def chosen_of(p):
    return {c.task_id: (c, c.members) for c in p.selected}


def first_flow(data, snap):
    t0 = now()
    est = ProtocolEstimators(snap)
    rows, agents = flow_rows(snap, est, strict=False)
    solved = solve_flow(rows, agents)
    if solved is None:
        return dict(status="NO_PLAN", detail="FLOW_INFEASIBLE", seconds=now() - t0), {}
    chosen, missed = legs(est, rows, solved[1])
    picks = [(t, md, m) for t, (md, m, _) in chosen.items()]
    fixed, rstatus = repair(data, chosen) if missed else ([], None)
    if fixed is None:                                   # repair failed: what the flow served on its own
        partial = as_plan(snap, est, picks) if picks else None
        return (dict(status="NO_PLAN", detail=f"REPAIR_{rstatus}; flow missed {len(missed)}", seconds=now() - t0),
                chosen_of(partial) if partial else {})
    p = as_plan(snap, est, picks + fixed)
    assert validate_plan(p, snap).valid
    out = dict(status="PLANNED", detail=f"repaired {len(missed)}", seconds=now() - t0)
    check(snap, p)
    return out, chosen_of(p)


def fair_flow(data, snap):
    t0 = now()
    f2 = Flow2(snap)
    bests = f2.run()
    plans, partial = [], None
    for b in bests:
        picks = [(t, md, m) for t, (md, m, _) in b["chosen"].items()]
        if b["missed"]:
            fixed, _ = repair(data, b["chosen"])
            if fixed is None:
                if partial is None or len(picks) > len(partial):
                    partial = picks
                continue
            picks += fixed
        p = as_plan(snap, f2.est, picks)
        plans.append((p.objective.planned_cost, p, picks))
    parts = f"solves {[b['solves'] for b in bests]}"
    if not plans:
        p = as_plan(snap, f2.est, partial) if partial else None
        return dict(status="NO_PLAN", detail="REPAIR_FAILED", seconds=now() - t0, parts=parts), (chosen_of(p) if p else {}), []
    cost, p, picks = min(plans, key=lambda x: x[0])
    assert validate_plan(p, snap).valid
    out = dict(status="PLANNED", detail=f"phases {len(bests)}", seconds=now() - t0, parts=parts)
    check(snap, p)
    return out, chosen_of(p), picks


def seeded(snap, generation, picks, base_seconds):
    t0 = now()
    est = ProtocolEstimators(snap)
    tasks = {x.task_id: x for x in snap.tasks}
    pool = {r.task_id: {c.candidate_id: c for c in r.candidates} for r in generation.reports}
    added = 0
    for task_id, md, m in picks:
        members = tuple(sorted(m))
        e, _ = est.choose(tasks[task_id], members, Mode(md))
        c = _candidate(snap.snapshot_id, tasks[task_id], Mode(md), members, e)
        added += c.candidate_id not in pool[task_id]
        pool[task_id][c.candidate_id] = c
    reports = tuple(dataclasses.replace(r, candidates=tuple(sorted(pool[r.task_id].values(), key=lambda c: c.candidate_id)))
                    for r in generation.reports)
    solved = ScipSolver().solve(snap, dataclasses.replace(generation, reports=reports))
    if solved.plan is None:
        return dict(status="NO_PLAN", detail=solved.status, seconds=base_seconds + now() - t0), {}
    assert validate_plan(solved.plan, snap).valid
    solve_s = now() - t0
    out = dict(status="PLANNED", detail=f"{solved.status}; added {added}", seconds=base_seconds + solve_s,
               parts=f"seeded solve {solve_s:.2f}s")
    check(snap, solved.plan)
    return out, chosen_of(solved.plan)


def main():
    out_path, agents, tasks, seed, factor = sys.argv[1], *(int(x) for x in sys.argv[2:6])
    warm = build(10, 0.2, "even", 99)                  # imports and SCIP load, as e2_plans.py does
    plan(parse_scenario(dict(warm, network=derive_network(warm, WIDTH_KM))), ScipSolver())
    data = build(agents, tasks / agents, DISTRIBUTION, seed, SLOTS)
    scaled = dict(data, network=scale_messages(derive_network(data, WIDTH_KM), factor))
    snap = parse_scenario(scaled)
    snap.snapshot_id                                   # the record hash, paid before any clock starts
    base = dict(agents=agents, tasks=tasks, seed=seed, message_factor=factor, load_1min=round(os.getloadavg()[0], 2),
                e2_planner_cost=e2_planner_cost(agents, tasks, seed, factor))
    rows, cache = [], {}

    t = now()
    result = plan(snap, ScipSolver())
    planner_s = now() - t
    ours = {c.task_id: c for c in result.solver.plan.selected} if result.accepted else {}
    if ours:
        check(snap, result.solver.plan)
    assert (sum(c.total_cost for c in ours.values()) if ours else None) == base["e2_planner_cost"], "not E2's batch"
    bound = {r.task_id: min(c.total_cost for c in r.candidates) for r in result.generation.reports if r.candidates}
    row = dict(base, method="planner", status=result.planning_status, detail=result.solver.status if result.solver else "",
               seconds=planner_s, parts=f"search {result.generation.duration_ms / 1000:.2f}s, "
                                        f"solve {result.solver.duration_ms / 1000 if result.solver else 0:.2f}s")
    score(row, snap, {k: (c, c.members) for k, c in ours.items()}, ours, bound)
    rows.append(row)

    r2, chosen, picks = fair_flow(scaled, snap)
    row = dict(base, method="leader-region flow", **r2)
    score(row, snap, chosen, ours, bound, scaled, cache)
    rows.append(row)

    s = strict_proof(snap)
    rows.append(dict(base, method="strict flow", status="PROVES_INFEASIBLE" if s["proves"] else "NO_PROOF",
                     seconds=s["seconds"]))

    new = not os.path.exists(out_path)
    with open(out_path, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
        for r in rows:
            r["seconds"] = round(r["seconds"], 3)
            r.setdefault("served", 0)
            w.writerow(r)
    print(f"{agents},{tasks},{seed} x{factor}: " + "  ".join(
        f"{r['method']} {r['status']} {r.get('planned_cost', '')} {r['seconds']:.1f}s" for r in rows), flush=True)


if __name__ == "__main__":
    main()
