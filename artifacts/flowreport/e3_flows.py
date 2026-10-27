"""The flow-based methods on E3's own batches (throwaway; not recorded).

Batches are rebuilt exactly as prototypes/paper_experiments/e3_brute.py and e3_scaling.py build them
(gen_hubs.build with its default 1-2 free slots, regions at the given width). Two kinds of run:

  small AGENTS DISTRIBUTION SEED   E3's brute-force batches (20% tasks, 150 km): the planner's bounded search,
                                   the exact optimum (search exact, as e3_brute.py), both flows, the seeded ILP and
                                   the two naive rules. Costs are compared with the optimum on the same tasks.
  scale AGENTS PERCENT DISTRIBUTION WIDTH SEED
                                   E3's scaling batches: the planner (defaults), both flows, the seeded ILP, the
                                   strict proof and the two naive rules, all timed in this process; tasks served by
                                   each flow on its own (before repair) and after repair.
Planner costs must equal E3's recorded ones (a check that the batch is the same). Every method's time
starts after the record hash is paid and includes the production validator; the test oracle
(methods.check) runs outside the timed part.

Usage: python e3_flows.py OUT.csv small|scale ARGS...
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
from gen_hubs import build, derive_network                                              # noqa: E402
from e3_scaling import RULES, naive                                                     # noqa: E402
import pyscipopt                                                                        # noqa: E402,F401

from bft_mas.application import plan                                                    # noqa: E402
from bft_mas.candidates import _candidate                                               # noqa: E402
from bft_mas.domain import Mode                                                         # noqa: E402
from bft_mas.estimators import ProtocolEstimators                                       # noqa: E402
from bft_mas.interfaces.scenario import parse_scenario                                  # noqa: E402
from bft_mas.optimization.scip import ScipSolver                                        # noqa: E402
from bft_mas.optimization.validator import validate_plan                                # noqa: E402

E3 = os.path.join(HERE, "..", "..", "prototypes/paper_experiments/results/avg_")           # the new E3 runs (X28): avg_e3_brute.csv, avg_e3_more.csv
FIELDS = ["kind", "agents", "task_percent", "tasks", "distribution", "width_km", "seed", "regions", "method", "status",
          "detail", "served", "served_alone", "planned_cost", "reference_same_tasks", "seconds", "e3_cost", "load_1min"]
now = time.perf_counter


def costs(p):
    return {c.task_id: c.total_cost for c in p.selected}


def first_flow(data, snap):
    t0 = now()
    est = ProtocolEstimators(snap)
    rows, agents = flow_rows(snap, est, strict=False)
    solved = solve_flow(rows, agents)
    if solved is None:
        return dict(status="NO_PLAN", detail="FLOW_INFEASIBLE", seconds=now() - t0, served_alone=0), {}
    chosen, missed = legs(est, rows, solved[1])
    picks = [(t, md, m) for t, (md, m, _) in chosen.items()]
    fixed, rstatus = repair(data, chosen) if missed else ([], None)
    if fixed is None:
        p = as_plan(snap, est, picks) if picks else None
        return (dict(status="NO_PLAN", detail=f"REPAIR_{rstatus}", seconds=now() - t0, served_alone=len(chosen)),
                costs(p) if p else {})
    p = as_plan(snap, est, picks + fixed)
    assert validate_plan(p, snap).valid
    out = dict(status="PLANNED", detail=f"repaired {len(missed)}", seconds=now() - t0, served_alone=len(chosen))
    check(snap, p)
    return out, costs(p)


def fair_flow(data, snap):
    t0 = now()
    f2 = Flow2(snap)
    bests = f2.run()
    alone = max(len(b["chosen"]) for b in bests)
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
    if not plans:
        p = as_plan(snap, f2.est, partial) if partial else None
        return (dict(status="NO_PLAN", detail="REPAIR_FAILED", seconds=now() - t0, served_alone=alone),
                costs(p) if p else {}, [])
    cost, p, picks = min(plans, key=lambda x: x[0])
    assert validate_plan(p, snap).valid
    out = dict(status="PLANNED", detail=f"solves {[b['solves'] for b in bests]}", seconds=now() - t0, served_alone=alone)
    check(snap, p)
    return out, costs(p), picks


def seeded(snap, generation, picks, base_seconds):
    t0 = now()
    est = ProtocolEstimators(snap)
    tasks = {x.task_id: x for x in snap.tasks}
    pool = {r.task_id: {c.candidate_id: c for c in r.candidates} for r in generation.reports}
    for task_id, md, m in picks:
        members = tuple(sorted(m))
        e, _ = est.choose(tasks[task_id], members, Mode(md))
        c = _candidate(snap.snapshot_id, tasks[task_id], Mode(md), members, e)
        pool[task_id][c.candidate_id] = c
    reports = tuple(dataclasses.replace(r, candidates=tuple(sorted(pool[r.task_id].values(), key=lambda c: c.candidate_id)))
                    for r in generation.reports)
    solved = ScipSolver().solve(snap, dataclasses.replace(generation, reports=reports))
    if solved.plan is None:
        return dict(status="NO_PLAN", detail=solved.status, seconds=base_seconds + now() - t0), {}
    assert validate_plan(solved.plan, snap).valid
    out = dict(status="PLANNED", detail=solved.status, seconds=base_seconds + now() - t0)
    check(snap, solved.plan)
    return out, costs(solved.plan)


def run_planner(snap):
    t = now()
    r = plan(snap, ScipSolver())
    s = now() - t
    if r.accepted:
        check(snap, r.solver.plan)
    return r, s


def row_for(base, method, info, got, reference):
    """reference: {task_id: cost} to compare with, on the tasks this method served."""
    out = dict(base, method=method, **info)
    out["served"] = len(got)
    if got:
        out["planned_cost"] = sum(got.values())
        if reference and all(k in reference for k in got):
            out["reference_same_tasks"] = sum(reference[k] for k in got)
    return out


def small(agents, distribution, seed):
    data = build(agents, 0.2, distribution, seed)
    data = dict(data, network=derive_network(data, 150))
    snap_b = parse_scenario(dict(data, config=dict(data["config"], search="bounded")))
    snap_x = parse_scenario(dict(data, config=dict(data["config"], search="exact", generation_limit=500_000)))
    snap_b.snapshot_id, snap_x.snapshot_id
    found = [r for r in csv.DictReader(open(E3 + "e3_brute.csv")) if (int(r["agents"]), r["distribution"], int(r["seed"]))
             == (agents, distribution, seed)] if os.path.exists(E3 + "e3_brute.csv") else []
    e3 = found[0] if found else {"exact_status": "", "exact_planned_cost": "", "bounded_planned_cost": ""}   # new seeds
    base = dict(kind="small", agents=agents, task_percent=20, tasks=len(data["tasks"]), distribution=distribution,
                width_km=150, seed=seed, regions=len(snap_b.network.regions), load_1min=round(os.getloadavg()[0], 2))
    exact, xs = run_planner(snap_x)
    optimum = costs(exact.solver.plan) if exact.accepted else {}
    if e3["exact_status"] == "PLANNED":
        assert exact.accepted and sum(optimum.values()) == int(e3["exact_planned_cost"]), "not E3's batch"
    rows = [row_for(base, "optimum", dict(status=exact.planning_status, seconds=xs, e3_cost=e3["exact_planned_cost"]),
                    optimum, optimum)]
    bounded, bs = run_planner(snap_b)
    ours = costs(bounded.solver.plan) if bounded.accepted else {}
    if e3["bounded_planned_cost"]:
        assert sum(ours.values()) == int(e3["bounded_planned_cost"]), "not E3's batch"
    rows.append(row_for(base, "planner", dict(status=bounded.planning_status, seconds=bs, e3_cost=e3["bounded_planned_cost"]),
                        ours, optimum))
    info, got, picks = fair_flow(data, snap_b)
    rows.append(row_for(base, "leader-region flow", info, got, optimum))
    for rule in RULES:
        t = now()
        chosen, _ = naive(snap_b, rule)
        rows.append(row_for(base, rule, dict(status="RULE", seconds=now() - t),
                            {k: e.total_cost for k, (e, _) in chosen.items()}, optimum))
    return rows


def scale(agents, percent, distribution, width, seed):
    data = build(agents, percent / 100, distribution, seed)
    data = dict(data, network=derive_network(data, width))
    snap = parse_scenario(data)
    snap.snapshot_id
    # the recorded E3 row, or else the new planner-only run of the same batch (results/e3t), to check the batch
    import glob as _glob
    found = []
    for path in [p for p in [E3 + "e3_more.csv"] if os.path.exists(p)]:
        found += [r for r in csv.DictReader(open(path)) if r.get("agents") and (int(r["agents"]), int(r["task_percent"]),
                  r["distribution"], int(r["width_km"]), int(r["seed"])) == (agents, percent, distribution, width, seed)]
    e3 = found[0] if found else {"planned_cost": ""}
    base = dict(kind="scale", agents=agents, task_percent=percent, tasks=len(data["tasks"]), distribution=distribution,
                width_km=width, seed=seed, regions=len(snap.network.regions), load_1min=round(os.getloadavg()[0], 2))
    result, ps = run_planner(snap)
    ours = costs(result.solver.plan) if result.accepted else {}
    if e3["planned_cost"]:
        assert sum(ours.values()) == int(e3["planned_cost"]), "not E3's batch"
    rows = [row_for(base, "planner", dict(status=result.planning_status, seconds=ps, e3_cost=e3["planned_cost"],
                                          detail=f"search {result.generation.duration_ms / 1000:.2f}s"), ours, ours)]
    info, got, picks = fair_flow(data, snap)
    rows.append(row_for(base, "leader-region flow", info, got, ours))
    s = strict_proof(snap)
    rows.append(dict(base, method="strict flow", status="PROVES_INFEASIBLE" if s["proves"] else "NO_PROOF", seconds=s["seconds"]))
    for rule in RULES:
        t = now()
        chosen, _ = naive(snap, rule)
        rows.append(row_for(base, rule, dict(status="RULE", seconds=now() - t),
                            {k: e.total_cost for k, (e, _) in chosen.items()}, ours))
    return rows


def main():
    out_path, kind, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    warm = build(10, 0.2, "even", 99)
    plan(parse_scenario(dict(warm, network=derive_network(warm, 150))), ScipSolver())
    if kind == "small":
        rows = small(int(args[0]), args[1], int(args[2]))
    else:
        rows = scale(int(args[0]), int(args[1]), args[2], int(args[3]), int(args[4]))
    new = not os.path.exists(out_path)
    with open(out_path, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
        for r in rows:
            r["seconds"] = round(r["seconds"], 3)
            w.writerow(r)
    print(f"{kind} {' '.join(args)}: " + "  ".join(f"{r['method']} {r['status']} {r.get('planned_cost', '')}/"
                                                    f"{r.get('reference_same_tasks', '')} served {r.get('served', '')} "
                                                    f"{r['seconds']:.1f}s" for r in rows), flush=True)


if __name__ == "__main__":
    main()
