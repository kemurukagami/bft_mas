"""Milestone 2 acceptance checks (archive/docs/MILESTONE_2_PLAN.md section 8).

Timeline of the unmodified bft_f1 example (one BFT f=1 committee a1-a4, all in `east` with the
orchestrator and the client, 2 ms per message): setup ends at 10 ms, requests arrive at 12 ms,
work ends at 512 ms, results reach the collector at 514 ms, processing takes 100 ms, and the
commit is at 614 ms. The deadline is 1,000 ms and the enforced stop 1,100 ms (100 ms grace).
"""

from copy import deepcopy
from dataclasses import replace

import pytest

from bft_mas.bootstrap import plan_snapshot
from bft_mas.domain import SolveResult, to_data
from bft_mas.interfaces.simulation import parse_simulation
from bft_mas.optimization.scip import ScipSolver
from bft_mas.runtime import TERMINAL, SimulationInvariantError, SlotLedger, TaskState, recheck, transition
from bft_mas.simulation import exit_code, run_plan, simulate
from bft_mas.simulation.engine import Engine
from bft_mas.workloads import EXECUTORS

from scenarios import as_simulation, large_scenario, random_scenario

MEMBERS = ("a1", "a2", "a3", "a4")
CODE = EXECUTORS["code-function-v1"]
PLANS = {}


def planned(sim):
    """The accepted plan for the simulation's planning scenario, solved once per snapshot."""
    key = sim.planning.snapshot_id
    if key not in PLANS:
        result = plan_snapshot(sim.planning)
        assert result.accepted, (result.planning_status, result.reason)
        PLANS[key] = result.solver.plan
    return PLANS[key]


def run(data, faults=(), **settings):
    data = deepcopy(data)
    data["simulation"].update(settings, faults=list(faults))
    sim = parse_simulation(data)
    return run_plan(sim, planned(sim))


def task(result, task_id="task-1"):
    return next(t for t in result.tasks if t["task_id"] == task_id)


def member(result, agent_id, task_id="task-1"):
    attempt = next(a for a in result.attempts if a["task_id"] == task_id)
    return next(m for m in attempt["members"] if m["agent_id"] == agent_id)


def events(result, name, **match):
    return [e for e in result.journal if e["event"] == name and all(e.get(k) == v for k, v in match.items())]


def sel(type_, agent=None, task_id="task-1"):
    selector = {"type": type_, "task_id": task_id}
    return selector if agent is None else {**selector, "agent_id": agent}


def crash(agent, at=0):
    return {"id": f"crash-{agent}", "kind": "crash", "agent_id": agent, "at_ms": at}


def wrong(agent, output='{"sum":99}', **claimed):
    message = {"output": output, **({"claimed": claimed} if claimed else {})}
    return {"id": f"result-{agent}", "kind": "result", "task_id": "task-1", "agent_id": agent, "messages": [message]}


def drop(type_, agent=None):
    return {"id": f"drop-{type_}-{agent}", "kind": "drop", "message": sel(type_, agent)}


def durations(ms, agents=MEMBERS, task_id="task-1"):
    return [{"task_id": task_id, "agent_id": a, "duration_ms": ms} for a in agents]


class FixedSolver:
    def __init__(self, result):
        self.result = result

    def solve(self, snapshot, generation, model_path=None):
        return self.result


# -- fault-free runs and modes -------------------------------------------------------------------

@pytest.mark.parametrize("name,commit", [("direct", 514000), ("cft_f1", 564000), ("bft_f1", 614000)])
def test_fault_free_runs_commit_within_the_estimate(envelope, name, commit):
    result = simulate(parse_simulation(envelope(name)), ScipSolver())
    t = task(result)
    assert result.run_status == "COMPLETED" and exit_code(result) == 0
    assert result.planning.planning_status == "PLANNED"
    assert t["state"] == "SUCCEEDED" and t["harness"]["correct"] and t["harness"]["within_assumptions"]
    assert t["decided_at_us"] == t["observed_latency_us"] == commit <= t["estimated_latency_ms"] * 1000
    candidate = result.planning.solver.plan.selected[0]
    assert result.accounting["charged_cost"] == candidate.actual_total_cost <= candidate.total_cost <= 100
    assert all(a["cleanup"] == "STOPPED" for a in result.attempts)
    assert {m["release_reason"] for a in result.attempts for m in a["members"]} == {"COMPLETION_NOTICE"}
    assert result.manifest["run_id"] and t["attempt_id"] and t["agreement_backend"] == "central-sim-v1"


@pytest.mark.parametrize("mode", ["direct", "cft", "bft"])
def test_modes_stay_distinct_at_f0(envelope, mode):
    data = envelope("direct")
    data["planning"]["tasks"][0]["allowed_modes"] = [mode]
    result = run(data)
    membership = result.memberships[0]
    assert (membership["mode"], membership["threshold"], len(membership["members"])) == (mode, 1, 1)
    assert task(result)["state"] == "SUCCEEDED"


def test_bft_commits_despite_one_crash(envelope):
    result = run(envelope(), [crash("a2")])
    t = task(result)
    assert t["state"] == "SUCCEEDED" and t["decided_at_us"] == 614000
    assert t["harness"]["faulty_members"] == ["a2"] and t["harness"]["within_assumptions"]
    a2 = member(result, "a2")
    assert a2["started_at_us"] is None and a2["crashed_at_us"] == 0
    assert (a2["release_reason"], a2["hold_released_at_us"]) == ("ENFORCED_STOP", 1100000)
    assert result.metrics["cleanup_at_us"] == 1100000 and result.accounting["charged_cost"] == 78


def test_bft_commits_despite_one_wrong_value(envelope):
    t = task(run(envelope(), [wrong("a4")]))
    assert t["state"] == "SUCCEEDED" and t["committed"]["output"] == {"sum": 21} and t["harness"]["correct"]
    assert t["harness"]["malicious_members"] == ["a4"] and t["harness"]["within_assumptions"]
    assert sorted(t["evidence"]["vote_counts"].values()) == [1, 3]


def test_cft_commits_despite_one_crash(envelope):
    t = task(run(envelope("cft_f1"), [crash("a3")]))
    assert t["state"] == "SUCCEEDED" and t["decided_at_us"] == 564000


def test_fault_free_random_batches_commit_within_their_estimates(scenario):
    """Over random networks, modes, and batches: every task commits, no later than its estimate."""
    dispatched = 0
    for seed in range(40):
        sim = parse_simulation(as_simulation(random_scenario(scenario, seed)))
        planning = plan_snapshot(sim.planning)
        if not planning.accepted:
            continue
        dispatched += 1
        result = run_plan(sim, planning.solver.plan)
        assert result.run_status == "COMPLETED", seed
        estimates = {c.task_id: c.latency_ms for c in planning.solver.plan.selected}
        for t in result.tasks:
            assert t["decided_at_us"] <= estimates[t["task_id"]] * 1000, (seed, t["task_id"])
        assert all(c["charged_cost"] <= c["planned_cost"] <= c["budget"] for c in result.accounting["tasks"])
    assert dispatched >= 20


def test_a_bounded_search_plan_is_dispatched(scenario):
    sim = parse_simulation(as_simulation(large_scenario(scenario)))
    result = simulate(sim, ScipSolver())
    assert (result.planning.planning_status, result.planning.reason) == ("PLANNED", "BOUNDED_SEARCH")
    assert result.run_status == "COMPLETED" and len(result.tasks) == 3
    assert all(len(m["members"]) == 7 and m["threshold"] == 5 for m in result.memberships)


# -- votes ---------------------------------------------------------------------------------------

def test_duplicate_requests_execute_once(envelope):
    faults = [{"id": "now", "kind": "duplicate", "message": sel("request", "a1"), "copies": 2},
              {"id": "later", "kind": "duplicate", "message": sel("request", "a2"), "copies": 1, "after_ms": 550}]
    result = run(envelope(), faults)
    t = task(result)
    assert len(events(result, "work_started", agent_id="a1")) == 1
    assert len(events(result, "duplicate_request_ignored", agent_id="a1")) == 2
    assert len(events(result, "duplicate_request_resend", agent_id="a2")) == 1       # after it finished
    assert t["state"] == "SUCCEEDED" and t["evidence"]["duplicates"] == 1
    assert member(result, "a1")["worker_us"] == 500000
    assert result.metrics["messages"]["duplicated"] == {"request": 3}
    assert result.accounting["charged_cost"] == 78


def test_replays_spoofs_outsiders_and_equivocation_add_no_weight(envelope):
    data = envelope()
    outsider = deepcopy(data["planning"]["agents"][0])
    outsider.update(agent_id="a5", public_identity="agent-key-5")          # no quote, so never selected
    data["planning"]["agents"].append(outsider)

    def inject(fault_id, agent, output='{"sum":21}', **claimed):
        return {"id": fault_id, "kind": "inject", "task_id": "task-1", "agent_id": agent, "at_ms": 600,
                "output": output, "claimed": claimed}

    faults = [crash("a3"), crash("a4"), inject("again", "a1"), inject("spoof", "a2", sender="a3"),
              inject("replay", "a1", attempt_id="an-earlier-attempt"), inject("epoch", "a2", epoch=2),
              inject("digest", "a1", input_digest="0" * 64), inject("outsider", "a5"),
              inject("equivocate", "a2", output='{"sum":22}')]
    t = task(run(data, faults))
    evidence = t["evidence"]
    assert (t["state"], t["reason"]) == ("EXPIRED", "NO_QUORUM_BY_DEADLINE")
    assert sorted(evidence["votes"]) == ["a1", "a2"]
    assert {(r["sender"], r["reason"]) for r in evidence["rejected"]} == {
        ("a2", "SPOOFED_SENDER"), ("a1", "WRONG_CONTEXT:attempt_id"), ("a2", "WRONG_CONTEXT:epoch"),
        ("a1", "WRONG_CONTEXT:input_digest"), ("a5", "UNKNOWN_SENDER")}
    assert evidence["duplicates"] == 1 and [e["member"] for e in evidence["equivocations"]] == ["a2"]
    assert t["harness"]["exceeds_fault_bound"]


def test_minority_disagreement_does_not_fail_the_task(envelope):
    result = run(envelope(), [wrong("a4")], execution_ms=durations(800, ["a3"]))
    t = task(result)
    assert t["state"] == "SUCCEEDED" and t["decided_at_us"] == 914000      # waits for a3's result at 814 ms
    assert not events(result, "decision", task_id="task-1")[0]["detail"]["reason"]


def test_no_matching_quorum_fails_as_soon_as_no_value_can_win(envelope):
    result = run(envelope(), [wrong("a2", '{"sum":1}'), wrong("a3", '{"sum":2}'), wrong("a4", '{"sum":3}')])
    t = task(result)
    assert (t["state"], t["reason"], t["decided_at_us"]) == ("FAILED", "NO_MATCHING_QUORUM", 514000)
    assert len(t["evidence"]["votes"]) == 3                                  # decided before a4's vote
    assert result.run_status == "COMPLETED_WITH_FAILURES" and exit_code(result) == 7
    assert result.diagnostics["late_messages"] == 1


def test_silent_and_invalid_results_expire_with_evidence(envelope):
    faults = [{"id": "quiet", "kind": "silent", "task_id": "task-1", "agent_id": "a1"},
              wrong("a2", "not json"), wrong("a3", '{"sum":' + " " * 5000 + "21}"),
              wrong("a4", '{"sum":21}', output_digest="0" * 64)]
    result = run(envelope(), faults)
    t = task(result)
    assert (t["state"], t["reason"]) == ("EXPIRED", "NO_QUORUM_BY_DEADLINE")
    assert t["evidence"]["silent_members"] == ["a1"] and t["evidence"]["votes"] == {}
    assert [(r["sender"], r["reason"]) for r in t["evidence"]["rejected"]] == [
        ("a2", "MALFORMED_OUTPUT"), ("a3", "OUTPUT_TOO_LARGE"), ("a4", "OUTPUT_DIGEST_MISMATCH")]
    assert member(result, "a1")["release_reason"] == "ENFORCED_STOP"       # silence never releases a hold
    assert t["deadline_missed"] and result.metrics["deadline_misses"] == 1


def test_direct_mode_can_commit_a_wrong_value(envelope):
    t = task(run(envelope("direct"), [wrong("a1", '{"sum":16}')]))
    assert t["state"] == "SUCCEEDED" and t["committed"]["output"] == {"sum": 16}
    assert t["harness"]["correct"] is False and t["harness"]["expected"]["output"] == {"sum": 15}
    assert t["harness"]["exceeds_fault_bound"]


# -- time ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("deadline,state,decided", [("2026-09-28T12:00:00.625Z", "SUCCEEDED", 625000),
                                                    ("2026-09-28T12:00:00.624999Z", "EXPIRED", 624999)])
def test_quorum_plus_processing_at_the_deadline(envelope, deadline, state, decided):
    data = envelope()
    data["planning"]["tasks"][0]["deadline_at"] = deadline
    t = task(run(data, execution_ms=durations(511)))                       # commit at 625 ms
    assert (t["state"], t["decided_at_us"]) == (state, decided)
    if state == "EXPIRED":
        assert t["reason"] == "QUORUM_PROCESSING_PENDING"


def test_zero_durations_follow_the_event_priorities(envelope):
    data = envelope()
    data["planning"]["config"]["setup_ms"] = 0
    links = [{"between": pair, "latency_ms": 0} for pair in (["east", "east"], ["east", "west"], ["west", "west"])]
    result = run(data, execution_ms=durations(0), link_latency_ms=links, collector_ms={"bft": 0})
    assert task(result)["state"] == "SUCCEEDED" and task(result)["decided_at_us"] == 0
    kinds = [e["event"] for e in result.journal]
    assert kinds.count("result_received") == 4                              # every delivery precedes the decision
    assert kinds.index("decision") > max(i for i, k in enumerate(kinds) if k == "result_received")


def test_cancellation_at_the_commit_instant_wins(envelope):
    result = run(envelope(), [{"id": "stop", "kind": "cancel", "task_id": "task-1", "at_ms": 614}])
    t = task(result)
    assert (t["state"], t["reason"], t["decided_at_us"]) == ("CANCELLED", "SCRIPTED_CANCELLATION", 614000)
    assert [e["detail"]["state"] for e in events(result, "decision")] == ["CANCELLED"]
    assert result.accounting["charged_cost"] == 78


def test_cancellation_stops_running_work(envelope):
    result = run(envelope(), [{"id": "stop", "kind": "cancel", "task_id": "task-1", "at_ms": 100}])
    t = task(result)
    assert t["state"] == "CANCELLED" and t["cleanup_at_us"] == 104000
    assert {member(result, a)["state"] for a in MEMBERS} == {"STOPPED"}
    assert member(result, "a1")["worker_us"] == 90000                       # from 12 ms to 102 ms
    assert "result" not in result.metrics["messages"]["sent"]
    assert result.accounting["charged_cost"] == 78


def test_decision_precedes_cleanup_and_late_results_change_nothing(envelope):
    result = run(envelope("cft_f1"), [drop("cancel", "a3")], execution_ms=durations(900, ["a3"]))
    t = task(result)
    assert (t["state"], t["decided_at_us"], t["cleanup_at_us"]) == ("SUCCEEDED", 564000, 914000)
    assert result.diagnostics["late_messages"] == 1 and events(result, "late_result", agent_id="a3")


def test_a_delayed_decision_notice_delays_cleanup_not_the_decision(envelope):
    slow = durations(2000, ["a4"])
    prompt = run(envelope(), execution_ms=slow)
    delayed = run(envelope(), [{"id": "slow", "kind": "delay", "message": sel("decision"), "extra_ms": 200}],
                  execution_ms=slow)
    for result in (prompt, delayed):
        assert (task(result)["state"], task(result)["decided_at_us"]) == ("SUCCEEDED", 614000)
    assert task(prompt)["cleanup_at_us"] == 620000 and task(delayed)["cleanup_at_us"] == 820000


@pytest.mark.parametrize("lost", ["decision", "cancel", "completion"])
def test_lost_cleanup_messages_hold_slots_until_the_boundary(envelope, lost):
    result = run(envelope(), [drop(lost, None if lost == "decision" else "a4")], execution_ms=durations(2000, ["a4"]))
    a4 = member(result, "a4")
    assert task(result)["state"] == "SUCCEEDED"
    assert (a4["release_reason"], a4["hold_released_at_us"]) == ("ENFORCED_STOP", 1100000)
    assert a4["ended_at_us"] == (618000 if lost == "completion" else 1100000)


def test_a_request_after_cancellation_cannot_start_work(envelope):
    faults = [drop("request", "a4"), drop("completion", "a1"),          # a1's hold keeps the run open
              {"id": "copy", "kind": "duplicate", "message": sel("request", "a4"), "copies": 1, "after_ms": 300},
              {"id": "stop", "kind": "cancel", "task_id": "task-1", "at_ms": 100}]
    result = run(envelope(), faults)
    refused = events(result, "request_refused", agent_id="a4")
    assert [e["at_us"] for e in refused] == [312000] and member(result, "a4")["started_at_us"] is None


def two_tasks(envelope):
    """direct example with a second task; the planner gives task-1 to a1 and task-2 to a2 (west)."""
    data = envelope("direct")
    second = deepcopy(data["planning"]["tasks"][0])
    second.update(task_id="task-2", deadline_at="2026-09-28T12:00:03Z")
    data["planning"]["tasks"].append(second)
    data["planning"]["quotes"] += [dict(q, task_id="task-2") for q in data["planning"]["quotes"]]
    data["simulation"]["stop_grace_ms"] = 0
    return data


@pytest.mark.parametrize("delay,duration,state,reason", [
    (988, 0, "FINISHED", None),                    # arrives at the boundary; zero-duration work precedes the stop
    (988, 5, "STOPPED", None),                     # starts at the boundary, then the enforced stop ends it
    (1100, 0, "WAITING", "AFTER_STOP_BOUNDARY"),   # arrives after the boundary: cannot start
])
def test_requests_at_and_after_the_enforced_stop(envelope, delay, duration, state, reason):
    faults = [{"id": "late", "kind": "delay", "message": sel("request", "a1"), "extra_ms": delay},
              drop("cancel", "a1")]
    result = run(two_tasks(envelope), faults,
                 execution_ms=[{"task_id": "task-1", "agent_id": "a1", "duration_ms": duration},
                               {"task_id": "task-2", "agent_id": "a2", "duration_ms": 2500}])
    assert [m["members"] for m in result.memberships] == [["a1"], ["a2"]]
    a1 = member(result, "a1")
    assert a1["state"] == state and task(result)["state"] == "EXPIRED"
    assert (a1["release_reason"], a1["hold_released_at_us"]) == ("ENFORCED_STOP", 1000000)
    if reason:
        assert events(result, "request_refused", agent_id="a1")[0]["detail"]["reason"] == reason
    else:
        assert (a1["started_at_us"], a1["ended_at_us"]) == (1000000, 1000000)
    assert task(result, "task-2")["state"] == "SUCCEEDED"


# -- dispatch gate -------------------------------------------------------------------------------

@pytest.mark.parametrize("case,delay,reason", [
    ("deadline", 500, "task-1:INSUFFICIENT_REMAINING_TIME"),
    ("quote", 400, "task-1:a1:EXPIRED_QUOTE"),
    ("heartbeat", 1001, "task-1:a1:STALE_HEARTBEAT"),
])
def test_planning_delay_rejects_the_whole_batch(envelope, case, delay, reason):
    data = envelope()
    if case != "deadline":
        data["planning"]["tasks"][0]["deadline_at"] = "2026-09-28T12:00:10Z"
    if case == "quote":
        for quote in data["planning"]["quotes"]:
            quote["expires_at"] = "2026-09-28T12:00:00.400Z"
    if case == "heartbeat":
        data["planning"]["config"]["heartbeat_max_age_ms"] = 1000
    data["simulation"]["planning_delay_ms"] = delay
    result = simulate(parse_simulation(data), ScipSolver())
    assert result.planning.accepted and result.run_status == "DISPATCH_REJECTED" and exit_code(result) == 6
    assert reason in result.dispatch["recheck_reasons"]
    assert result.attempts == [] and result.accounting["charged_cost"] == 0 and result.manifest["run_id"] is None
    assert result.manifest["plan_id"] and task(result)["state"] == "READY"


@pytest.mark.parametrize("delay,dispatched", [(0, True), (1, False)])
def test_an_estimate_ending_exactly_at_the_deadline_may_dispatch(envelope, delay, dispatched):
    data = envelope()
    data["planning"]["tasks"][0]["deadline_at"] = "2026-09-28T12:00:00.624Z"       # the estimate is 624 ms
    result = run(data, planning_delay_ms=delay)
    assert result.dispatch["dispatched"] == dispatched


@pytest.mark.parametrize("delay,dispatched", [(399, True), (400, False)])
def test_a_quote_expiring_at_the_decision_time_is_expired(envelope, delay, dispatched):
    data = envelope()
    data["planning"]["tasks"][0]["deadline_at"] = "2026-09-28T12:00:10Z"
    for quote in data["planning"]["quotes"]:
        quote["expires_at"] = "2026-09-28T12:00:00.400Z"
    result = run(data, planning_delay_ms=delay)
    assert result.dispatch["dispatched"] == dispatched


@pytest.mark.parametrize("delay,state", [(1000, "READY"), (1001, "EXPIRED")])
def test_only_tasks_past_their_deadline_expire_without_dispatch(envelope, delay, state):
    t = task(run(envelope(), planning_delay_ms=delay))
    assert (t["state"], t["attempt_id"]) == (state, None)
    assert t["reason"] == ("DEADLINE_PASSED_BEFORE_DISPATCH" if state == "EXPIRED" else None)


def test_unaccepted_planning_never_dispatches(envelope):
    sim = parse_simulation(envelope())
    for solver, status, code in [(FixedSolver(SolveResult("FEASIBLE_LIMIT", plan=planned(sim))), "UNRESOLVED", 4),
                                 (FixedSolver(SolveResult("NO_SOLUTION_LIMIT")), "UNRESOLVED", 4),
                                 (FixedSolver(SolveResult("INFEASIBLE")), "INFEASIBLE", 3),
                                 (FixedSolver(SolveResult("ERROR", error="boom")), "ERROR", 5)]:
        result = simulate(sim, solver)
        assert result.run_status == "NOT_DISPATCHED" and result.planning.planning_status == status
        assert exit_code(result) == code and result.attempts == [] and result.accounting["charged_cost"] == 0
        assert result.manifest["run_id"] is None and task(result)["state"] == "READY"


def test_generation_limit_and_an_empty_bounded_pool_never_dispatch(envelope):
    data = envelope()
    data["planning"]["config"].update(search="exact", generation_limit=1)
    data["planning"]["tasks"][0]["allowed_modes"] = ["cft", "bft"]          # 4 + 1 possible committees
    result = simulate(parse_simulation(data), ScipSolver())
    assert (result.run_status, result.planning.planning_status, exit_code(result)) == ("NOT_DISPATCHED", "GENERATION_LIMIT", 4)
    data = envelope()
    data["planning"]["config"]["search"] = "bounded"
    result = simulate(parse_simulation(data), FixedSolver(SolveResult("INFEASIBLE")))
    assert (result.planning.planning_status, result.planning.reason) == ("UNRESOLVED", "BOUNDED_SEARCH_NO_PLAN")
    assert result.run_status == "NOT_DISPATCHED" and exit_code(result) == 4


def test_an_infeasible_batch_expires_only_overdue_tasks(envelope):
    data = envelope()
    data["planning"]["tasks"][0]["budget"] = 1
    for delay, state in ((0, "READY"), (1500, "EXPIRED")):
        data["simulation"]["planning_delay_ms"] = delay
        result = simulate(parse_simulation(data), ScipSolver())
        assert result.planning.planning_status == "INFEASIBLE" and exit_code(result) == 3
        assert task(result)["state"] == state


def test_recheck_reports_changed_records(envelope):
    sim = parse_simulation(envelope())
    snapshot, selected = sim.planning, planned(sim).selected
    now = snapshot.planning_time
    assert recheck(snapshot, selected, now) == ()

    def agents(agent_id, **changes):
        return replace(snapshot, agents=tuple(replace(a, **changes) if a.agent_id == agent_id else a
                                              for a in snapshot.agents))
    cases = {
        "task-1:a2:AGENT_VERSION_CHANGED": agents("a2", version=2),
        "task-1:a1:UNAVAILABLE": agents("a1", available=False),
        "a4:INSUFFICIENT_FREE_SLOTS": agents("a4", available_slots=0),
        "task-1:TASK_VERSION_CHANGED": replace(snapshot, tasks=tuple(replace(t, version=2) for t in snapshot.tasks)),
        "task-1:a3:QUOTE_VERSION_CHANGED": replace(snapshot, quotes=tuple(
            replace(q, version=2) if q.agent_id == "a3" else q for q in snapshot.quotes)),
        "task-1:a2:MISSING_QUOTE": replace(snapshot, quotes=tuple(q for q in snapshot.quotes if q.agent_id != "a2")),
    }
    for reason, current in cases.items():
        assert reason in recheck(snapshot, selected, now, current), reason


# -- slots, charges, transport, identity ---------------------------------------------------------

def test_slot_holds_are_all_or_none_within_the_assignable_baseline(envelope):
    data = envelope()
    data["planning"]["agents"][0].update(capacity_slots=3, available_slots=1)   # two slots occupied externally
    sim = parse_simulation(data)
    selected = planned(sim).selected
    ledger = SlotLedger(sim.planning)
    assert ledger.baseline["a1"] == 1
    assert ledger.reserve(selected, 0) and not ledger.reserve(selected, 0)
    assert dict(ledger.held) == {a: 1 for a in MEMBERS}
    assert ledger.release("task-1", "a1", 5, "TEST") and not ledger.release("task-1", "a1", 6, "TEST")
    assert ledger.slot_microseconds == 5 and ledger.held["a1"] == 0
    result = run_plan(sim, planned(sim))
    # Held slot time (4 holds of 514 ms) over the assignable slots (4) times dispatch-to-cleanup (614 ms).
    assert result.metrics["slot_utilization"] == pytest.approx(4 * 514000 / (4 * 614000))


@pytest.mark.parametrize("faults", [
    [], [crash("a2")], [{"id": "stop", "kind": "cancel", "task_id": "task-1", "at_ms": 100}],
    [{"id": "copies", "kind": "duplicate", "message": sel("result", "a1"), "copies": 3}],
])
def test_the_charge_is_the_exact_cost_whatever_happens(envelope, faults):
    accounting = run(envelope(), faults).accounting
    assert accounting["tasks"] == [{"task_id": "task-1", "budget": 100, "planned_cost": 90, "charged_cost": 78}]
    assert (accounting["planned_cost"], accounting["charged_cost"]) == (90, 78)


def test_link_latency_sets_message_delays(envelope):
    base = run(envelope())
    slower = run(envelope(), link_latency_ms=[{"between": ["east", "east"], "latency_ms": 7}])
    assert slower.manifest["plan_id"] == base.manifest["plan_id"]          # an override does not change the plan
    starts = lambda result: [e["at_us"] for e in events(result, "work_started")]
    assert [s - b for s, b in zip(starts(slower), starts(base))] == [5000] * 4
    assert task(slower)["decided_at_us"] - task(base)["decided_at_us"] == 10000
    data = envelope()                                                       # the default is the planning table
    data["planning"]["network"]["links"][0]["latency_ms"] = 3
    assert starts(run(data)) == [13000] * 4


@pytest.mark.parametrize("start,end,delivered", [(512, 513, False), (513, 514, True), (514, 515, False), (0, 1, True)])
def test_partitions_drop_sends_and_deliveries_in_half_open_intervals(envelope, start, end, delivered):
    cut = {"id": "cut", "kind": "partition", "links": [{"from": "agent:a4", "to": "collector:task-1"}],
           "start_ms": start, "end_ms": end}
    t = task(run(envelope(), [cut]))
    assert t["state"] == "SUCCEEDED" and ("a4" in t["evidence"]["votes"]) == delivered
    assert t["harness"]["network_faults"] == ([] if delivered else ["cut"])


def test_a_partition_that_leaves_no_quorum_expires(envelope):
    cut = {"id": "cut", "kind": "partition", "start_ms": 0, "end_ms": 5000,
           "links": [{"from": "agent:a3", "to": "collector:task-1"}, {"from": "agent:a4", "to": "collector:task-1"}]}
    t = task(run(envelope(), [cut]))
    assert t["state"] == "EXPIRED" and t["evidence"]["silent_members"] == ["a3", "a4"]


def test_fault_model_labels(envelope):
    cft = task(run(envelope("cft_f1"), [wrong("a3")]))
    assert cft["state"] == "SUCCEEDED"
    assert cft["harness"]["outside_crash_assumptions"] and not cft["harness"]["within_assumptions"]
    bft = task(run(envelope(), [crash("a1"), crash("a2")]))
    assert bft["harness"]["exceeds_fault_bound"] and bft["harness"]["faulty_members"] == ["a1", "a2"]
    assert bft["state"] == "EXPIRED"


def test_unused_overrides_and_faults_are_reported(envelope):
    data = envelope()
    outsider = deepcopy(data["planning"]["agents"][0])
    outsider.update(agent_id="a5", public_identity="agent-key-5")
    data["planning"]["agents"].append(outsider)
    result = run(data, [crash("a5")], execution_ms=durations(1, ["a5"]))
    assert result.diagnostics["unused_faults"] == ["crash-a5"]
    assert result.diagnostics["unused_execution_overrides"] == [{"task_id": "task-1", "agent_id": "a5", "duration_ms": 1}]


def test_same_plan_and_trace_for_different_solver_seeds(envelope):
    traces = []
    for seed in (0, 7):
        data = envelope()
        data["planning"]["config"]["seed"] = seed
        result = simulate(parse_simulation(data), ScipSolver())
        plan = [(c.members, c.mode, c.leader) for c in result.planning.solver.plan.selected]
        tasks = [{k: v for k, v in t.items() if k != "attempt_id"} for t in result.tasks]
        traces.append((plan, result.journal, tasks, result.manifest["simulation_id"]))
    assert traces[0][:3] == traces[1][:3] and traces[0][3] != traces[1][3]


def test_fixed_plan_runs_reproduce_exactly(envelope):
    faults = [crash("a2", at=300), wrong("a4")]
    assert to_data(run(envelope(), faults)) == to_data(run(envelope(), faults))


def test_task_states_follow_the_transition_table():
    for terminal in TERMINAL:
        assert transition(TaskState.RUNNING, terminal) == terminal
        for other in TERMINAL:                                   # a terminal result is never overwritten
            with pytest.raises(SimulationInvariantError):
                transition(terminal, other)
    assert transition(TaskState.READY, TaskState.EXPIRED) == TaskState.EXPIRED     # only without an attempt
    for illegal in [(TaskState.READY, TaskState.RUNNING), (TaskState.RESERVED, TaskState.EXPIRED),
                    (TaskState.SUBMITTED, TaskState.RESERVED)]:
        with pytest.raises(SimulationInvariantError):
            transition(*illegal)


def test_the_engine_rejects_unknown_event_kinds(envelope):
    sim = parse_simulation(envelope())
    engine = Engine(sim, planned(sim).selected, {"task-1": "attempt"}, 0, SlotLedger(sim.planning))
    with pytest.raises(SimulationInvariantError, match="unknown event kind"):
        engine.push(0, "retry", "task-1")


def test_run_plan_rejects_a_plan_that_does_not_validate(envelope):
    sim = parse_simulation(envelope())
    plan = planned(sim)
    broken = replace(plan, selected=(replace(plan.selected[0], total_cost=1),))
    with pytest.raises(ValueError, match="does not validate"):
        run_plan(sim, broken)


# -- agreement on outputs that are not byte-identical (DEC-38) -------------------------------------

def without_latency_model(data):
    data = deepcopy(data)
    data["simulation"].pop("latency_model", None)
    return data


def math_wrong(agent, answer):
    return wrong(agent, '{"answer":"%s","reasoning":"scripted"}' % answer)


def test_a_math_committee_agrees_on_differently_written_answers(envelope):
    t = task(run(without_latency_model(envelope("math_bft"))))
    assert t["state"] == "SUCCEEDED" and t["harness"]["correct"]
    assert len(set(t["evidence"]["votes"].values())) == 1            # one key for three different outputs
    assert t["committed"]["member"] == "a1" and t["committed"]["output"]["answer"] == "-1/-4"


def test_byte_matching_cannot_agree_on_differently_written_answers(envelope):
    data = without_latency_model(envelope("math_bft"))
    data["planning"]["tasks"][0]["result_policy"] = "exact-output-v1"
    t = task(run(data))
    # a1 and a2 answer at about 12 s, a3 at about 240 s: three different keys, so no value can reach 3.
    assert (t["state"], t["reason"]) == ("FAILED", "NO_MATCHING_QUORUM")
    assert len(set(t["evidence"]["votes"].values())) == 3


@pytest.mark.parametrize("fault,outcome", [(math_wrong("a4", "1/3"), "VOTE"), (math_wrong("a2", "a quarter"), "UNPARSEABLE_ANSWER")])
def test_one_faulty_math_member_is_outvoted(envelope, fault, outcome):
    result = run(without_latency_model(envelope("math_bft")), [fault])
    t = task(result)
    assert t["state"] == "SUCCEEDED" and t["harness"]["correct"] and t["harness"]["within_assumptions"]
    assert outcome in [e["detail"]["counted_as"] for e in events(result, "result_received", agent_id=fault["agent_id"])]


def test_a_code_committee_agrees_on_equivalent_programs(envelope):
    result = run(envelope("code_cft"))
    t = task(result)
    assert t["state"] == "SUCCEEDED" and t["harness"]["correct"] and t["decided_at_us"] == 564000
    programs = {CODE.execute(dict(parse_simulation(envelope("code_cft")).inputs)["artifact:cft_f1-code-function-v1"], a)["program"]
                for a in ("a1", "a2", "a3")}
    assert len(programs) > 1 and len(set(t["evidence"]["votes"].values())) == 1


def test_a_failing_program_is_not_a_vote(envelope):
    result = run(envelope("code_cft"), [wrong("a1", '{"program":"x*x+2"}')])
    t = task(result)
    assert t["state"] == "SUCCEEDED" and t["committed"]["member"] == "a2"
    assert t["evidence"]["rejected"][0]["reason"] == "FAILED_TESTS"


SUBTLE = '{"program":"x*x+1+x*(x-1)*(x-2)*(x+3)"}'                    # passes the tests, differs on the probes
SNEAKY = '{"program":"x*x+1+x*(x-1)*(x-2)*(x+3)*(x-5)*(x-10)*(x+7)*(x-100)"}'   # agrees on tests and probes


def test_colluding_wrong_programs_beyond_f_can_win(envelope):
    t = task(run(envelope("code_cft"), [wrong("a2", SUBTLE), wrong("a3", SUBTLE)]))
    assert t["state"] == "SUCCEEDED" and t["harness"]["correct"] is False
    assert t["harness"]["exceeds_fault_bound"]                       # two faulty members, f = 1


def code_bft(envelope):
    """bft_f1 (four members, f = 1) running the code task of code_cft."""
    data, code = envelope("bft_f1"), envelope("code_cft")
    (ref, payload), = code["inputs"].items()
    for agent in data["planning"]["agents"]:
        agent["executors"], agent["result_policies"] = ["code-function-v1"], ["test-agreement-v1"]
    data["planning"]["tasks"][0].update(executor="code-function-v1", result_policy="test-agreement-v1",
                                        input_ref=ref, input_digest=code["planning"]["tasks"][0]["input_digest"])
    data["inputs"] = {ref: payload}
    return data


def test_probe_agreement_cannot_see_beyond_its_probes(envelope):
    """One faulty member, within BFT's bound, sends a program that matches on every test and probe
    but is wrong elsewhere. It shares the honest key and, as the first vote, becomes the committed
    program: agreement on behavior is only as strong as the inputs it was checked on."""
    t = task(run(code_bft(envelope), [wrong("a1", SNEAKY)]))
    assert t["state"] == "SUCCEEDED" and t["committed"]["member"] == "a1"
    assert t["harness"]["within_assumptions"] and t["harness"]["correct"] is False
