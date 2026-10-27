"""The methods compared on the edge-case batches (throwaway, not recorded).

ILP side
  exact     the planner with complete enumeration (search "exact", no generation limit): the proven
            optimum or a proof of infeasibility. Tier S only; the ground truth there.
  planner   the planner as configured (search "auto", generation limit 100,000): exact when the batch is
            small enough, else the bounded search (E2's sizes).
  bounded   the planner with search "bounded" (what it does at scale), on any batch.
  seeded    SCIP over the bounded pool plus flow's committees (after leaders and repair): the combined
            method recommended earlier.
Flow side
  flow      every task's members at once by min-cost flow (OR-Tools, C++), within slots. Arcs: (task, agent)
            pairs that pass the eligibility rules and a deadline check each member must pass alone (setup +
            orchestrator latency + execution + agreement time). Arc cost: compute + dispatch and completion +
            member->client. One mode per task: f >= 1 with CFT and BFT allowed takes CFT when enough agents
            pass the CFT checks, else BFT; f = 0 keeps every allowed mode (all size 1). Ties: costs x K plus
            the agent's rank by ID, so the flow chosen is fixed by rule. Then leaders: estimators.choose per
            task (the cheapest valid mode among the members' common modes); a task whose members have no
            leader within the deadline and budget is missed.
  repair    the planner on the missed tasks, on the slots flow's served tasks leave.
  strict    the flow relaxation used as a proof: agents that pass any allowed mode, the smallest committee
            size. If it has no flow, no plan exists.
Every plan any method returns passes `check`: the production validator, tests/oracle.committee for every
committee (message lists: cost, latency within the deadline, cost within the budget), coverage, slots and
distinct members.
"""
import dataclasses
import os
import sys
import time
from collections import Counter

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))   # the repository
sys.path.append(os.path.join(ROOT, "artifacts/flowreport/lib"))   # OR-Tools 9.15, not in bft-mas
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "src"))      # this checkout's package
import numpy as np                                                           # noqa: E402
from ortools.graph.python import min_cost_flow                               # noqa: E402
import oracle                                                                # noqa: E402

from bft_mas.application import plan                                         # noqa: E402
from bft_mas.candidates import _candidate                                    # noqa: E402
from bft_mas.domain import AssignmentPlan, Mode, committee_size, objective   # noqa: E402
from bft_mas.estimators import ProtocolEstimators                            # noqa: E402
from bft_mas.interfaces.scenario import parse_scenario                       # noqa: E402
from bft_mas.optimization.scip import ScipSolver                             # noqa: E402
from bft_mas.optimization.validator import validate_plan                     # noqa: E402
from bft_mas.policies import eligibility_reason, remaining_microseconds      # noqa: E402


def snapshot(data, **config):
    snap = parse_scenario(dict(data, config=dict(data["config"], **config)) if config else data)
    snap.snapshot_id                       # the record hash every plan needs: paid before any timing
    return snap


def check(snap, p):
    report = validate_plan(p, snap)
    assert report.valid, report.errors
    tasks = {t.task_id: t for t in snap.tasks}
    by_task = {}
    for q in snap.quotes:
        by_task.setdefault(q.task_id, []).append(q)
    for c in p.selected:
        # the oracle rebuilds its quote table on every call: give it only this task's quotes
        light = dataclasses.replace(snap, quotes=tuple(by_task[c.task_id]))
        o = oracle.committee(light, tasks[c.task_id], c.mode, c.members, c.leader)
        assert o["total"] == c.total_cost and o["latency"] == c.latency_ms, c.task_id
        assert o["latency"] * 1000 <= remaining_microseconds(tasks[c.task_id], snap), c.task_id
        assert o["total"] <= tasks[c.task_id].budget, c.task_id
        assert len(set(c.members)) == len(c.members) == committee_size(c.mode, c.f)
    assert sorted(c.task_id for c in p.selected) == sorted(tasks)
    use = Counter(a for c in p.selected for a in c.members)
    assert all(use[a.agent_id] <= a.available_slots for a in snap.agents)
    return p.objective.planned_cost


def committees(p):
    return [(c.task_id, str(c.mode), list(c.members)) for c in p.selected]


def ilp(snap):
    t = time.perf_counter()
    r = plan(snap, ScipSolver())
    row = dict(status=r.planning_status, reason=r.reason, seconds=time.perf_counter() - t,
               generation=r.generation.status, pool=sum(len(x.candidates) for x in r.generation.reports))
    if r.accepted:
        row.update(cost=check(snap, r.solver.plan), committees=committees(r.solver.plan), solver=r.solver.status,
                   tie_break=r.solver.tie_break)
    return row, r


# ---- flow ------------------------------------------------------------------------------------------------

def flow_rows(snap, est, strict):
    setup, agreement = snap.config.setup_ms, est.agreement
    price, lat, region, o = est.price, est.latency, est.region, est.orchestrator
    agents = sorted(snap.agents, key=lambda a: a.agent_id)
    average = snap.config.cost_model == "protocols-average-v1"
    rows = []
    for task in snap.tasks:
        f, left, c = task.fault_tolerance, remaining_microseconds(task, snap), task.client_region

        def usable(a, md):
            q = est.quotes.get((task.task_id, a.agent_id))
            return a.available_slots > 0 and eligibility_reason(a, task, md, snap, q) is None

        # Under the average model a CFT follower only checks, after some leader's run: the fastest run any eligible
        # agent could make bounds that leader's part from below, so the test below stays a necessary condition.
        fastest = {md: min((lat[o, region[a.agent_id]] + est.quotes[task.task_id, a.agent_id].execution_ms
                            for a in agents if usable(a, md)), default=None) for md in task.allowed_modes}

        def ok(a, md):
            if not usable(a, md):
                return False
            q = est.quotes[task.task_id, a.agent_id]
            mine = setup + lat[o, region[a.agent_id]] + q.execution_ms + agreement[md][f]       # it runs the task
            if average and md == Mode.BFT:                       # every member runs, then ranks
                mine += q.ranking_ms
            if average and md == Mode.CFT and f > 0:             # it leads and runs, or follows and checks
                follows = setup + fastest[md] + q.check_ms + agreement[md][f]
                mine = min(mine, follows)
            return mine * 1000 <= left

        modes = sorted(task.allowed_modes, key=str)
        if not strict and f > 0 and len(modes) > 1:
            enough = sum(ok(a, Mode.CFT) for a in agents) >= committee_size(Mode.CFT, f)
            modes = [Mode.CFT] if enough else [m for m in modes if m != Mode.CFT]
        n = min(committee_size(m, f) for m in modes)
        arcs = []
        for rank, a in enumerate(agents):
            good = [m for m in modes if ok(a, m)]
            if good:
                r = region[a.agent_id]
                arcs.append((rank, a.agent_id, est.quotes[task.task_id, a.agent_id].compute_cost
                             + 2 * price[o, r] + price[r, c], good))
        rows.append((task, modes, n, arcs))
    return rows, agents


def solve_flow(rows, agents):
    """(objective, [[(agent_id, modes)] per task]) or None when no flow serves every task."""
    T, A = len(rows), len(agents)
    need = [n for _, _, n, _ in rows]
    K = sum(need) * A + 1                  # the rank term never outweighs one credit: ties only
    flat = [(i, rank, aid, cost, good) for i, (_, _, _, arcs) in enumerate(rows) for rank, aid, cost, good in arcs]
    tails = np.concatenate([np.zeros(T, dtype=np.int64), np.array([1 + x[0] for x in flat], dtype=np.int64),
                            1 + T + np.arange(A)])
    heads = np.concatenate([1 + np.arange(T), np.array([1 + T + x[1] for x in flat], dtype=np.int64),
                            np.full(A, 1 + T + A)])
    caps = np.concatenate([np.array(need, dtype=np.int64), np.ones(len(flat), dtype=np.int64),
                           np.array([a.available_slots for a in agents], dtype=np.int64)])
    costs = np.concatenate([np.zeros(T, dtype=np.int64), np.array([x[3] * K + x[1] for x in flat], dtype=np.int64),
                            np.zeros(A, dtype=np.int64)])
    mcf = min_cost_flow.SimpleMinCostFlow()
    mcf.add_arcs_with_capacity_and_unit_cost(tails, heads, caps, costs)
    mcf.set_nodes_supplies(np.array([0, 1 + T + A]), np.array([sum(need), -sum(need)]))
    status = mcf.solve()
    if status != mcf.OPTIMAL:
        return None
    picked, value = [[] for _ in rows], 0
    flows = mcf.flows(np.arange(T, T + len(flat)))
    for (i, _, aid, cost, good), x in zip(flat, flows):
        if x > 0:
            picked[i].append((aid, good))
            value += cost
    return value, picked


def legs(est, rows, picked):
    chosen, missed = {}, {}
    for (task, _, _, _), members in zip(rows, picked):
        ids = tuple(sorted(a for a, _ in members))
        common = sorted(set.intersection(*(set(g) for _, g in members)), key=str)
        best, why = None, set()
        for md in common:
            e, reasons = est.choose(task, ids, md)
            if e is None:
                why.update(reasons)
            elif best is None or e.total_cost < best[1].total_cost:
                best = (md, e)
        if best:
            chosen[task.task_id] = (best[0], ids, best[1])
        else:
            missed[task.task_id] = "+".join(sorted(why)) or "NO_COMMON_MODE"
    return chosen, missed


def repair(data, chosen):
    """The planner on the tasks flow missed, on the slots left: ([(task, mode, members)] or None, status)."""
    used = Counter(a for _, m, _ in chosen.values() for a in m)
    missed = {t["task_id"] for t in data["tasks"]} - set(chosen)
    if not missed:
        return [], "NONE_MISSED"
    agents = [dict(a, available_slots=a["available_slots"] - used.get(a["agent_id"], 0)) for a in data["agents"]]
    reduced = dict(data, agents=agents, tasks=[t for t in data["tasks"] if t["task_id"] in missed],
                   quotes=[q for q in data["quotes"] if q["task_id"] in missed])
    r = plan(parse_scenario(reduced), ScipSolver())
    if not r.accepted:
        return None, r.planning_status
    return [(c.task_id, c.mode, c.members) for c in r.solver.plan.selected], r.planning_status


def as_plan(snap, est, picks):
    """An AssignmentPlan of [(task_id, mode, members)], each with its leader by estimators.choose."""
    tasks = {t.task_id: t for t in snap.tasks}
    order = {t.task_id: i for i, t in enumerate(snap.tasks)}
    selected = []
    for t, md, m in sorted(picks, key=lambda x: order[x[0]]):
        members = tuple(sorted(m))
        e, _ = est.choose(tasks[t], members, Mode(md))
        selected.append(_candidate(snap.snapshot_id, tasks[t], Mode(md), members, e))
    selected = tuple(selected)
    return AssignmentPlan(snap.snapshot_id, selected, objective(selected))


def flow_method(data, snap):
    """flow -> leaders -> repair. Returns (flow row, flow+repair row, the committees for seeding)."""
    t0 = time.perf_counter()
    est = ProtocolEstimators(snap)
    rows, agents = flow_rows(snap, est, strict=False)
    t1 = time.perf_counter()
    solved = solve_flow(rows, agents)
    t2 = time.perf_counter()
    if solved is None:
        row = dict(status="FLOW_INFEASIBLE", seconds=t2 - t0, build=t1 - t0, solve=t2 - t1, served=0)
        return row, dict(status="NO_PLAN", reason="FLOW_INFEASIBLE", seconds=t2 - t0), []
    value, picked = solved
    chosen, missed = legs(est, rows, picked)
    t3 = time.perf_counter()
    row = dict(status="ALL_SERVED" if not missed else "MISSED", seconds=t3 - t0, build=t1 - t0, solve=t2 - t1,
               leaders=t3 - t2, served=len(chosen), missed=Counter(missed.values()), flow_value=value)
    fixed, rstatus = repair(data, chosen)
    t4 = time.perf_counter()
    picks = [(t, md, m) for t, (md, m, _) in chosen.items()]
    if fixed is None:
        return row, dict(status="NO_PLAN", reason=f"REPAIR_{rstatus}", seconds=t4 - t0, repair=t4 - t3,
                         repaired=len(missed)), picks
    picks += fixed
    p = as_plan(snap, est, picks)
    t5 = time.perf_counter()
    return row, dict(status="PLANNED", cost=check(snap, p), seconds=t5 - t0, repair=t4 - t3, assemble=t5 - t4,
                     repaired=len(missed)), picks


def strict_proof(snap):
    t = time.perf_counter()
    est = ProtocolEstimators(snap)
    rows, agents = flow_rows(snap, est, strict=True)
    return dict(proves=solve_flow(rows, agents) is None, seconds=time.perf_counter() - t)


def seeded(snap, generation, picks):
    """SCIP over a bounded pool plus the given committees."""
    t = time.perf_counter()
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
    row = dict(status=solved.status, seconds=time.perf_counter() - t, added=added)
    if solved.plan is not None:
        row["cost"] = check(snap, solved.plan)
    return row
