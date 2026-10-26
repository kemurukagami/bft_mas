"""Among equal-cost optimal plans, the planner returns one fixed by rule."""

from dataclasses import replace

import pytest

from bft_mas.bootstrap import plan_snapshot
from bft_mas.interfaces.scenario import parse_scenario
import oracle
from scenarios import large_scenario, random_scenario


def identical_agents(scenario, tasks=1):
    """Three interchangeable agents (same region, same quote) and direct tasks."""
    data = scenario("direct")
    template, quote = data["agents"][0], data["quotes"][0]
    data["agents"] = [dict(template, agent_id=f"a{i}", public_identity=f"key-{i}") for i in (1, 2, 3)]
    data["tasks"] = [dict(data["tasks"][0], task_id=f"task-{i}") for i in range(1, tasks + 1)]
    data["quotes"] = [dict(quote, task_id=t["task_id"], agent_id=a["agent_id"]) for t in data["tasks"] for a in data["agents"]]
    return data


@pytest.mark.parametrize("seed", range(5))
def test_identical_agents_resolve_to_the_first(scenario, seed):
    data = identical_agents(scenario)
    data["config"]["seed"] = seed                       # the solver's seed must not matter
    result = plan_snapshot(parse_scenario(data))
    assert result.solver.status == "OPTIMAL" and result.solver.tie_break == "LEXICOGRAPHIC"
    assert result.solver.plan.selected[0].members == ("a1",)


def test_tasks_are_resolved_in_task_order(scenario):
    result = plan_snapshot(parse_scenario(identical_agents(scenario, tasks=3)))
    assert {c.task_id: c.members for c in result.solver.plan.selected} == {
        "task-1": ("a1",), "task-2": ("a2",), "task-3": ("a3",)}
    assert result.solver.plan.objective.planned_cost == 3 * 15


def test_mode_order_breaks_ties_at_zero_fault_tolerance(scenario):
    data = identical_agents(scenario)
    data["tasks"][0]["allowed_modes"] = ["direct", "cft", "bft"]     # equal cost in every mode
    for quote in data["quotes"]:                                     # a lone BFT member's ranking, here free
        quote.update(ranking_ms=0, ranking_cost=0)
    candidate, = plan_snapshot(parse_scenario(data)).solver.plan.selected
    assert (candidate.mode, candidate.members) == ("bft", ("a1",))   # modes are ordered by name


@pytest.mark.parametrize("seed", range(40))
def test_heavily_tied_batches_match_the_oracle(scenario, seed):
    snapshot = parse_scenario(random_scenario(scenario, seed, prices=(5, 6)))   # almost every quote is equal
    expected = oracle.lexicographic_optimum(snapshot)
    result = plan_snapshot(snapshot)
    if expected is None:
        assert result.planning_status == "INFEASIBLE"
    else:
        assert result.solver.tie_break == "LEXICOGRAPHIC" and result.validation.valid
        assert result.solver.plan.objective.planned_cost == oracle.exhaustive_plan_cost(snapshot)
        assert {c.task_id: (c.mode, c.members) for c in result.solver.plan.selected} == expected


def test_no_tie_break_without_a_proven_optimum(scenario):
    data = scenario("feasible_capacity")
    data["config"]["solver_time_limit_ms"] = 0
    result = plan_snapshot(parse_scenario(data))
    assert result.solver.status == "NO_SOLUTION_LIMIT" and result.solver.tie_break is None


def test_bounded_plans_do_not_depend_on_the_solver_seed(scenario):
    data = large_scenario(scenario)
    for quote in data["quotes"]:
        quote["compute_cost"] = 10                      # many interchangeable agents per region
    snapshot = parse_scenario(data)
    plans = []
    for seed in (0, 3, 11):
        result = plan_snapshot(replace(snapshot, config=replace(snapshot.config, seed=seed)))
        assert (result.planning_status, result.reason, result.solver.tie_break) == ("PLANNED", "BOUNDED_SEARCH", "LEXICOGRAPHIC")
        plans.append([(c.task_id, c.mode, c.members, c.leader) for c in result.solver.plan.selected])
    assert plans[0] == plans[1] == plans[2]
