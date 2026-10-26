"""The bounded search: exact per task, valid but not necessarily optimal per batch."""

from dataclasses import replace
import random
import time

import numpy as np
import pytest

from bft_mas.bootstrap import plan_snapshot
from bft_mas.candidates import generate
from bft_mas.candidates.bounded import Search, _skyband
from bft_mas.estimators import ProtocolEstimators
from bft_mas.interfaces.scenario import parse_scenario
import oracle
from scenarios import large_scenario, random_scenario


def bounded(data):
    data["config"]["search"] = "bounded"
    return parse_scenario(data)


@pytest.mark.parametrize("seed", range(60))
def test_matches_oracle_per_task_and_never_overclaims(scenario, seed):
    snapshot = bounded(random_scenario(scenario, seed))
    generation = generate(snapshot)
    assert generation.status == "BOUNDED" and not generation.candidate_search_complete
    free = {a.agent_id for a in snapshot.agents if a.available_slots > 0}
    for task, report in zip(snapshot.tasks, generation.reports):
        # Each task's cheapest committee among agents with a free slot is found exactly.
        want = min((cost for _, members, cost in oracle.options(snapshot, task) if set(members) <= free), default=None)
        got = min((c.total_cost for c in report.candidates), default=None)
        assert got == want, task.task_id
    expected = oracle.exhaustive_plan_cost(snapshot)
    result = plan_snapshot(snapshot)
    if result.planning_status == "PLANNED":
        assert result.reason == "BOUNDED_SEARCH" and result.accepted and result.validation.valid
        assert expected is not None and result.solver.plan.objective.planned_cost >= expected
    elif result.planning_status == "INFEASIBLE":        # only claimed with a proof
        assert expected is None and result.reason == "NO_FEASIBLE_CANDIDATE"
    else:                                               # no plan found: says nothing about feasibility
        assert (result.planning_status, result.reason) == ("UNRESOLVED", "BOUNDED_SEARCH_NO_PLAN")
        assert not result.accepted


def test_auto_uses_enumeration_up_to_the_limit_and_the_bounded_search_beyond(scenario):
    data = scenario("feasible_capacity")
    assert generate(parse_scenario(data)).status == "COMPLETE"
    data["config"]["generation_limit"] = 9
    result = plan_snapshot(parse_scenario(data))
    assert result.generation.status == "BOUNDED" and result.generation.estimated_groups == 10
    assert (result.planning_status, result.reason, result.accepted) == ("PLANNED", "BOUNDED_SEARCH", True)
    assert result.solver.plan.objective.planned_cost == 151
    data["config"]["search"] = "exact"
    assert plan_snapshot(parse_scenario(data)).planning_status == "GENERATION_LIMIT"


def test_large_batch_is_planned(scenario):
    data = large_scenario(scenario)                     # 40 agents, three BFT tasks with f = 2
    start = time.perf_counter()
    result = plan_snapshot(parse_scenario(data))
    assert time.perf_counter() - start < 30
    assert result.generation.estimated_groups == 3 * 18_643_560 > result.generation.group_limit
    assert (result.generation.status, result.planning_status, result.reason) == ("BOUNDED", "PLANNED", "BOUNDED_SEARCH")
    assert result.validation.valid and len(result.solver.plan.selected) == 3
    assert all(len(c.members) == 7 for c in result.solver.plan.selected)
    assert all(len(report.candidates) <= 5 for report in result.generation.reports)   # one per leader region, plus greedy's
    data["config"]["search"] = "exact"
    assert plan_snapshot(parse_scenario(data)).planning_status == "GENERATION_LIMIT"


def test_pool_infeasibility_is_not_a_proof(scenario):
    result = plan_snapshot(bounded(scenario("infeasible_capacity")))
    assert (result.planning_status, result.reason) == ("UNRESOLVED", "BOUNDED_SEARCH_NO_PLAN")
    assert result.solver.status == "INFEASIBLE" and not result.accepted


def test_task_without_any_committee_is_infeasible(scenario):
    data = scenario()
    data["agents"].pop()                                # three agents cannot form a four-member committee
    data["quotes"] = [q for q in data["quotes"] if q["agent_id"] != "a4"]
    result = plan_snapshot(bounded(data))
    assert (result.planning_status, result.reason) == ("INFEASIBLE", "NO_FEASIBLE_CANDIDATE")
    assert dict(result.generation.reports[0].group_rejections) == {"bft:INSUFFICIENT_QUALIFIED_AGENTS": 1}


def test_agents_without_free_slots_are_excluded(scenario):
    data = scenario()
    data["agents"][0]["available_slots"] = 0
    exact = plan_snapshot(parse_scenario(data))         # enumeration keeps the committee; SCIP proves the conflict
    assert (exact.planning_status, exact.reason) == ("INFEASIBLE", "BATCH_CAPACITY_INFEASIBLE")
    result = plan_snapshot(bounded(data))               # the bounded search never builds it
    assert (result.planning_status, result.reason) == ("INFEASIBLE", "NO_FEASIBLE_CANDIDATE")


def test_greedy_retries_with_the_stuck_task_first(scenario):
    """task-1 takes the cheap agent a1, which is the only one task-2 can afford."""
    data = scenario("direct")
    data["agents"].append(dict(data["agents"][0], agent_id="a3", public_identity="agent-key-3"))
    data["tasks"].append(dict(data["tasks"][0], task_id="task-2"))
    quote = data["quotes"][0]
    data["quotes"] = [dict(quote, task_id="task-1", agent_id="a1", compute_cost=1),
                      dict(quote, task_id="task-1", agent_id="a2", compute_cost=10),
                      dict(quote, task_id="task-2", agent_id="a1", compute_cost=1),
                      dict(quote, task_id="task-2", agent_id="a3", compute_cost=500)]
    snapshot = bounded(data)
    estimators = ProtocolEstimators(snapshot)
    pools = {(t.task_id, m): tuple(a for (task_id, a) in estimators.quotes if task_id == t.task_id)
             for t in snapshot.tasks for m in t.allowed_modes}
    plan = Search(snapshot, estimators.quotes, pools).greedy()
    assert {task: tuple(snapshot.agents[i].agent_id for i in members) for task, (_, members) in plan.items()} == {
        "task-1": ("a2",), "task-2": ("a1",)}
    result = plan_snapshot(snapshot)
    assert (result.planning_status, result.reason) == ("PLANNED", "BOUNDED_SEARCH")
    assert {c.task_id: c.members for c in result.solver.plan.selected} == {"task-1": ("a2",), "task-2": ("a1",)}


@pytest.mark.parametrize("seed", range(20))
def test_skyband_keeps_every_capped_top(seed):
    """For every time limit, the k cheapest agents that fit are found in the shortlist."""
    rng = random.Random(seed)
    k, n = rng.randint(1, 5), rng.randint(0, 40)
    times = np.array([rng.randint(0, 12) for _ in range(n)], dtype=np.int64)    # agents in price order
    kept = _skyband(times, k)
    assert list(kept) == sorted(kept)
    for limit in range(-1, 14):
        assert list(kept[times[kept] <= limit][:k]) == list(np.flatnonzero(times <= limit)[:k])


def test_deadline_caps_match_enumeration_on_a_larger_batch(scenario):
    """Binding deadlines force the latency-cap enumeration; compare with exact enumeration."""
    data = large_scenario(scenario, agents=14, tasks=4, f=1, regions=4, seed=7, modes=("cft", "bft"))
    for index, task in enumerate(data["tasks"]):
        task["deadline_at"] = ["2026-09-28T12:00:00.560Z", "2026-09-28T12:00:00.640Z"][index % 2]
    snapshot = bounded(data)
    exact = generate(replace(snapshot, config=replace(snapshot.config, search="exact")))
    assert exact.status == "COMPLETE"
    rejected = sum(n for report in exact.reports for reason, n in report.group_rejections if "DEADLINE" in reason)
    assert rejected > 0                                 # the deadlines really bind
    for full, pool in zip(exact.reports, generate(snapshot).reports):
        assert min(c.total_cost for c in pool.candidates) == min(c.total_cost for c in full.candidates)
