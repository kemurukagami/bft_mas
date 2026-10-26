"""Plan and execute one task batch in virtual time (milestone 2; DESIGN.md section 5).

`simulate` plans with an injected solver and runs the accepted plan. `run_plan` runs a fixed plan,
which must pass the independent plan validator, for replay and focused tests.
"""

from collections import Counter
from dataclasses import dataclass, replace
from datetime import timedelta
from time import perf_counter

from bft_mas import __version__
from bft_mas.application import PlanningResult, Solver, plan as plan_batch
from bft_mas.domain import AssignmentPlan, Mode, to_data
from bft_mas.optimization.validator import validate_plan
from bft_mas.runtime import (
    CHARGING_POLICY, EPOCH, SIMULATOR_VERSION, TRANSPORT_MODEL, SimulationInvariantError,
    SlotLedger, TaskState, attempt_id, charge, plan_id, recheck, run_id, threshold, transition,
)
from bft_mas.simulation.engine import Engine
from bft_mas.simulation.latency import Sampler
from bft_mas.simulation.records import MessageFault, Partition, SimulationInput
from bft_mas.workloads import EXECUTORS, digest

EXIT_CODES = {"COMPLETED": 0, "INVALID_INPUT": 2, "ERROR": 5, "DISPATCH_REJECTED": 6, "COMPLETED_WITH_FAILURES": 7}
NOT_DISPATCHED_EXIT = {"INFEASIBLE": 3, "GENERATION_LIMIT": 4, "UNRESOLVED": 4, "ERROR": 5}


@dataclass(frozen=True)
class SimulationResult:
    run_status: str
    reason: str | None
    manifest: dict
    input: dict
    planning: PlanningResult | None
    dispatch: dict
    memberships: list
    attempts: list
    tasks: list
    accounting: dict
    metrics: dict
    journal: list
    diagnostics: dict
    replications: dict | None = None      # summary over every replication when a latency model is used


def exit_code(result: SimulationResult) -> int:
    if result.run_status == "NOT_DISPATCHED":
        return NOT_DISPATCHED_EXIT[result.planning.planning_status]
    return EXIT_CODES[result.run_status]


def simulate(sim: SimulationInput, solver: Solver) -> SimulationResult:
    start = perf_counter()
    planning = plan_batch(sim.planning, solver)
    wall = {"planning_ms": (perf_counter() - start) * 1000}
    return _run(sim, planning.solver.plan if planning.accepted else None, planning, wall)


def run_plan(sim: SimulationInput, plan: AssignmentPlan) -> SimulationResult:
    report = validate_plan(plan, sim.planning)
    if not report.valid:
        raise ValueError(f"the plan does not validate against the snapshot: {', '.join(report.errors)}")
    return _run(sim, plan, None, {})


def _runtime_versions(sim: SimulationInput) -> dict:
    tasks = sim.planning.tasks
    return {"simulator": SIMULATOR_VERSION, "agreement_backend": sim.agreement_backend,
            "workloads": sorted({t.executor for t in tasks}), "result_policies": sorted({t.result_policy for t in tasks}),
            "charging": CHARGING_POLICY, "transport": TRANSPORT_MODEL}


def _undispatched_tasks(sim: SimulationInput, decision_time) -> list:
    """Planning not accepted or dispatch rejected: only tasks already past their deadline expire."""
    tasks = []
    for task in sim.planning.tasks:
        state = transition(TaskState.SUBMITTED, TaskState.READY)
        expired = task.deadline_at < decision_time        # a deadline equal to the decision time is not expired
        if expired:
            state = transition(state, TaskState.EXPIRED)
        tasks.append({"task_id": task.task_id, "state": str(state),
                      "reason": "DEADLINE_PASSED_BEFORE_DISPATCH" if expired else None, "attempt_id": None})
    return tasks


def _run(sim: SimulationInput, plan: AssignmentPlan | None, planning: PlanningResult | None,
         wall: dict) -> SimulationResult:
    snapshot = sim.planning
    decision_us = sim.planning_delay_ms * 1000
    decision_time = snapshot.planning_time + timedelta(microseconds=decision_us)
    versions = _runtime_versions(sim)
    solver = planning.solver.solver_version if planning is not None and planning.solver else None
    manifest = {"simulation_id": sim.simulation_id, "snapshot_id": snapshot.snapshot_id, "plan_id": None,
                "run_id": None, "virtual_time_zero": to_data(snapshot.planning_time),
                "versions": {"software": __version__, "solver": solver, **versions}}
    dispatch = {"decision_at_us": decision_us, "decision_time": to_data(decision_time), "dispatched": False,
                "recheck_reasons": [], "selected_candidates": []}
    common = dict(manifest=manifest, input=sim.normalized(), planning=planning, dispatch=dispatch)
    budgets = {t.task_id: t.budget for t in snapshot.tasks}
    nothing = {"policy": CHARGING_POLICY, "tasks": [], "planned_cost": 0, "charged_cost": 0, "observed_worker_us": 0}

    def undispatched(status, reason):
        return SimulationResult(status, reason, **common, memberships=[], attempts=[],
                                tasks=_undispatched_tasks(sim, decision_time), accounting=nothing,
                                metrics={"dispatched_tasks": 0, "completion_rate": None},
                                journal=[], diagnostics={"wall_clock": wall})

    if plan is None:
        return undispatched("NOT_DISPATCHED", planning.planning_status)
    manifest["plan_id"] = plan_id(snapshot.snapshot_id, plan.selected)
    dispatch["selected_candidates"] = sorted(c.candidate_id for c in plan.selected)
    reasons = recheck(snapshot, plan.selected, decision_time)
    if reasons:
        dispatch["recheck_reasons"] = list(reasons)
        return undispatched("DISPATCH_REJECTED", "DISPATCH_RECHECK_FAILED")

    manifest["run_id"] = run = run_id(sim.simulation_id, manifest["plan_id"], versions)
    attempts = {c.task_id: attempt_id(run, c.task_id) for c in plan.selected}
    dispatch["dispatched"] = True
    model = sim.latency_model
    first, outcomes = None, []
    try:
        # Each replication redraws the latency model with the next seed; the first is reported in full.
        for i in range(model.replications if model else 1):
            # One orchestrator operation: hold every slot, charge every task, create the attempts.
            ledger = SlotLedger(snapshot)
            if not ledger.reserve(plan.selected, decision_us):
                raise SimulationInvariantError("slot holds failed after a successful recheck")
            charges = charge(plan.selected, budgets)
            sampler = Sampler(model, model.seed + i) if model else None
            engine = Engine(sim, plan.selected, attempts, decision_us, ledger, sampler).run()
            first = first or engine
            if model:
                outcomes.append(_outcome(sim, engine))
    except SimulationInvariantError as exc:
        return SimulationResult("ERROR", str(exc), **common, memberships=[], attempts=[], tasks=[],
                                accounting=nothing, metrics={}, journal=[], diagnostics={"wall_clock": wall})
    result = _report(sim, plan, first, charges, common, wall)
    return replace(result, replications=_summary(sim, plan, outcomes)) if model else result


def _committed_value(run):
    return None if run.committed is None else run.collector.outputs[run.committed][1]


def _correct(sim, task_id, value) -> bool | None:
    if value is None:
        return None
    task = next(t for t in sim.planning.tasks if t.task_id == task_id)
    return EXECUTORS[task.executor].correct(value, dict(sim.inputs)[task.input_ref])


def _outcome(sim, engine: Engine) -> dict:
    """What the replication summary needs from one run; the engine itself is not kept."""
    tasks = {}
    for task_id, run in engine.runs.items():
        succeeded = run.state == TaskState.SUCCEEDED
        tasks[task_id] = (str(run.state), run.decided_at - engine.dispatch if succeeded else None,
                          _correct(sim, task_id, _committed_value(run)))
    over = sum(engine.duration[key] > engine.quoted_ms[key] * 1000 for key in engine.duration)
    return {"tasks": tasks, "members": len(engine.duration), "over_quote": over}


def _percentile(sorted_values, q):
    """Nearest-rank percentile of an already sorted list."""
    return sorted_values[max(0, -(-q * len(sorted_values) // 100) - 1)]


def _summary(sim, plan, outcomes) -> dict:
    model = sim.latency_model
    tasks = []
    for c in sorted(plan.selected, key=lambda c: c.task_id):
        states = Counter(o["tasks"][c.task_id][0] for o in outcomes)
        commits = sorted(o["tasks"][c.task_id][1] for o in outcomes if o["tasks"][c.task_id][1] is not None)
        correct = [o["tasks"][c.task_id][2] for o in outcomes if o["tasks"][c.task_id][2] is not None]
        tasks.append({
            "task_id": c.task_id, "mode": str(c.mode), "members": len(c.members),
            "estimated_latency_ms": c.latency_ms, "states": dict(sorted(states.items())),
            "success_rate": states["SUCCEEDED"] / len(outcomes),
            "deadline_miss_rate": states["EXPIRED"] / len(outcomes),
            "correct_rate": sum(correct) / len(correct) if correct else None,
            "commit_ms": None if not commits else {
                name: _percentile(commits, q) / 1000 for name, q in (("p50", 50), ("p90", 90), ("p99", 99), ("max", 100))},
            "commits_over_estimate_rate": sum(t > c.latency_ms * 1000 for t in commits) / len(outcomes),
        })
    members = sum(o["members"] for o in outcomes)
    return {"count": len(outcomes), "seeds": [model.seed, model.seed + len(outcomes) - 1],
            "run_status": dict(sorted(Counter(
                "COMPLETED" if all(t[0] == "SUCCEEDED" for t in o["tasks"].values()) else "COMPLETED_WITH_FAILURES"
                for o in outcomes).items())),
            "tasks": tasks, "member_over_quote_rate": sum(o["over_quote"] for o in outcomes) / members}


def _report(sim, plan, engine: Engine, charges, common, wall) -> SimulationResult:
    selected = sorted(plan.selected, key=lambda c: c.task_id)
    tasks_by_id = {t.task_id: t for t in sim.planning.tasks}
    memberships, attempts, tasks = [], [], []
    for c in selected:
        run = engine.runs[c.task_id]
        membership = {"task_id": c.task_id, "attempt_id": run.attempt_id, "epoch": EPOCH, "mode": str(c.mode),
                      "f": c.f, "members": list(c.members), "leader": c.leader,
                      "threshold": threshold(c.mode, c.f), "agreement_backend": run.backend}
        if run.kind == "bft":     # prepare and commit quorums of 2f+1; the client accepts f+1 equal replies
            membership.update(reply_threshold=run.ctx.f + 1, primaries=list(run.ctx.primaries))
        elif run.kind == "cft":   # an answer goes out once f+1 members store it; the client keeps the first
            membership.update(reply_threshold=1, leaders=list(run.ctx.leaders))
        memberships.append(membership)
        members = []
        for member in c.members:
            ex = engine.executions[c.task_id, member]
            released = engine.ledger.released.get((c.task_id, member))
            members.append({
                "agent_id": member, "state": ex.state, "started_at_us": ex.started_at, "ended_at_us": ex.ended_at,
                "execution_us": engine.duration[c.task_id, member],
                "duration_source": engine.duration_source[c.task_id, member],
                "quoted_execution_ms": engine.quoted_ms[c.task_id, member],
                "output_tokens": engine.output_tokens.get((c.task_id, member)),
                "worker_us": None if ex.started_at is None else ex.ended_at - ex.started_at,
                "crashed_at_us": engine.crashed.get(member),
                "hold_released_at_us": released and released[0], "release_reason": released and released[1],
            })
        attempts.append({"attempt_id": run.attempt_id, "task_id": c.task_id, "epoch": EPOCH,
                         "decision": str(run.state), "cleanup": "STOPPED" if run.cleanup_at is not None else "STOPPING",
                         "cleanup_at_us": run.cleanup_at, "members": members})
        task = tasks_by_id[c.task_id]
        expected = EXECUTORS[task.executor].execute(dict(sim.inputs)[task.input_ref])
        succeeded = run.state == TaskState.SUCCEEDED
        committed = run.collector.outputs[run.committed] if succeeded else None
        tasks.append({
            "task_id": c.task_id, "state": str(run.state), "reason": run.reason, "attempt_id": run.attempt_id,
            "agreement_backend": run.backend, "decided_at_us": run.decided_at,
            "cleanup_at_us": run.cleanup_at,
            # The agreed output, its digest, and the first member that sent it.
            "committed": ({"digest": run.committed, "member": committed[0], "output": committed[1]}
                          if succeeded else None),
            "estimated_latency_ms": c.latency_ms,
            "observed_latency_us": run.decided_at - engine.dispatch if succeeded else None,
            "agreement_latency_us": run.decided_at - run.collector.first_vote_at if succeeded else None,
            "deadline_missed": run.state == TaskState.EXPIRED,
            "evidence": {**run.collector.evidence(), **({"protocol": _protocol(run)} if run.protocol else {})},
            # The harness's view; it never influences placement, admission, or votes.
            "harness": _assessment(engine, c, run, expected, _correct(sim, c.task_id, committed and committed[1])),
        })
    succeeded = sum(t["state"] == "SUCCEEDED" for t in tasks)
    span = engine.closed_at - engine.dispatch
    capacity = sum(a.available_slots for a in sim.planning.agents)
    worker_us = sum(m["worker_us"] or 0 for a in attempts for m in a["members"])
    accounting = {"policy": CHARGING_POLICY, "tasks": [{"task_id": t, **charges[t]} for t in sorted(charges)],
                  "planned_cost": sum(v["planned_cost"] for v in charges.values()),
                  "charged_cost": sum(v["charged_cost"] for v in charges.values()),
                  "observed_worker_us": worker_us}
    metrics = {
        "dispatched_tasks": len(tasks), "succeeded_tasks": succeeded,
        "completion_rate": succeeded / len(tasks) if tasks else None,
        "deadline_misses": sum(t["deadline_missed"] for t in tasks),
        "dispatch_at_us": engine.dispatch, "cleanup_at_us": engine.closed_at,
        "slot_utilization": engine.ledger.slot_microseconds / (capacity * span) if capacity and span else None,
        "messages": {kind: dict(sorted(counts.items())) for kind, counts in engine.traffic.items()},
        "bytes": {kind: dict(sorted(counts.items())) for kind, counts in engine.traffic_bytes.items()},
        "undelivered_messages": len(engine.undelivered),
    }
    selected_pairs = {(c.task_id, m) for c in selected for m in c.members}
    diagnostics = {
        "unused_execution_overrides": [to_data(o) for o in sim.execution_ms if (o.task_id, o.agent_id) not in selected_pairs],
        "unused_faults": sorted(f.fault_id for f in sim.faults if not engine.applied.get(f.fault_id)),
        "late_messages": engine.late_messages, "undelivered_messages": engine.undelivered, "wall_clock": wall,
    }
    status = "COMPLETED" if succeeded == len(tasks) else "COMPLETED_WITH_FAILURES"
    return SimulationResult(status, None, **common, memberships=memberships, attempts=attempts, tasks=tasks,
                            accounting=accounting, metrics=metrics, journal=engine.journal, diagnostics=diagnostics)


NETWORK_FAULTS = (MessageFault, Partition)


def _protocol(run) -> dict:
    """Rank, then agree: each member's view, decision, and proofs, and the rule's computation on the
    decided bundle as the first member (by ID) that decided the client's result computed it. Propose, amend,
    rate: each member's view and decision, and how the client's answer was reached."""
    if run.kind == "cft":
        return {"leaders": list(run.ctx.leaders), "majority": run.ctx.majority,
                "members": {member: m.evidence() for member, m in sorted(run.members.items())},
                "answer": run.collector.how}
    accepted = run.collector.quorum[0] if run.collector.quorum else None
    outcome = next((m.decided[2] for _, m in sorted(run.members.items())
                    if m.decided is not None and run.collector.quorum and m.decided[2]["result"] == accepted), None)
    return {"primaries": list(run.ctx.primaries), "quorum": run.ctx.quorum,
            "members": {member: m.evidence() for member, m in sorted(run.members.items())},
            "rule": outcome}


def _assessment(engine: Engine, candidate, run, expected: dict, correct: bool | None) -> dict:
    """Harness-only checks: the committed value against the expected answer, and the injected
    faults against the mode's fault assumptions. Faulty identities are counted, not messages."""
    faults = engine.worker_faults.get(candidate.task_id, {})
    faulty = sorted(m for m, (_, at) in faults.items() if run.decided_at is None or at <= run.decided_at)
    malicious = sorted(m for m in faulty if faults[m][0] in ("result", "inject", "byzantine"))
    outside_crash = candidate.mode == Mode.CFT and bool(malicious)
    exceeds = len(faulty) > candidate.f
    network = sorted(f.fault_id for f in engine.sim.faults
                     if isinstance(f, NETWORK_FAULTS) and candidate.task_id in engine.applied.get(f.fault_id, ()))
    return {
        "expected": {"digest": digest(expected), "output": expected},
        "correct": correct,
        "faulty_members": faulty, "malicious_members": malicious,
        "exceeds_fault_bound": exceeds, "outside_crash_assumptions": outside_crash,
        "within_assumptions": not exceeds and not outside_crash,
        "network_faults": network,
    }
