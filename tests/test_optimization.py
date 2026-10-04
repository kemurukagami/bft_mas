from collections import Counter
from copy import deepcopy
from dataclasses import replace
from itertools import combinations, product
import random

import pytest

from bft_mas.application import plan
from bft_mas.bootstrap import plan_snapshot
from bft_mas.candidates import generate
from bft_mas.domain import AssignmentPlan, Mode, SolveResult, objective
from bft_mas.interfaces.scenario import parse_scenario
from bft_mas.optimization.scip import ScipSolver, map_status
from bft_mas.optimization.validator import validate_plan


@pytest.mark.parametrize("name,status,cost", [("direct", "PLANNED", 10), ("cft_f1", "PLANNED", 36),
                                            ("bft_f1", "PLANNED", 52), ("infeasible_capacity", "INFEASIBLE", None),
                                            ("feasible_capacity", "PLANNED", 62)])
def test_acceptance_examples(scenario, name, status, cost):
    result = plan_snapshot(parse_scenario(scenario(name)))
    assert result.planning_status == status, result
    if cost is not None:
        assert result.solver.status == "OPTIMAL"
        assert result.solver.plan.objective.monetary_cost == cost
        assert result.validation.valid and result.accepted
        assert result.solver.gap == 0
        assert result.solver.scaled_bound == pytest.approx(
            result.solver.plan.objective.scaled_total, rel=0, abs=1e-7)
    else:
        assert result.reason == "BATCH_CAPACITY_INFEASIBLE"
        assert result.solver.status == "INFEASIBLE"


def exhaustive_objective(snapshot):
    """Independent tiny-instance oracle, constructing its own groups and costs."""
    costs = {(q.task_id, q.agent_id): q for q in snapshot.quotes}
    distance = {(d.agent_a, d.agent_b): d.value for d in snapshot.distances}
    choices = []
    for task in snapshot.tasks:
        options = []
        for mode in task.allowed_modes:
            size = {Mode.DIRECT: 1, Mode.CFT: 2 * task.fault_tolerance + 1,
                    Mode.BFT: 3 * task.fault_tolerance + 1}[mode]
            for members in combinations(snapshot.agents, size):
                if any(not task.required_skills <= a.skills or mode not in a.modes for a in members):
                    continue
                quotes = [costs[task.task_id, a.agent_id] for a in members]
                price = sum(q.compute_cost + dict(q.communication_costs).get(mode, 0) for q in quotes)
                if price > task.budget:
                    continue
                latency = snapshot.config.setup_ms + max(q.execution_ms for q in quotes) + dict(snapshot.config.agreement_ms)[mode]
                if latency / 1000 > (task.deadline_at - snapshot.planning_time).total_seconds():
                    continue
                diameter = max((distance[tuple(sorted((a.agent_id, b.agent_id)))]
                                for a, b in combinations(members, 2)), default=0)
                objective_value = price * snapshot.config.lambda_denominator + diameter * snapshot.config.lambda_numerator
                options.append((tuple(a.agent_id for a in members), objective_value))
        choices.append(options)
    best = None
    capacities = {a.agent_id: a.available_slots for a in snapshot.agents}
    for assignment in product(*choices):
        usage = Counter(a for members, _ in assignment for a in members)
        if any(count > capacities[a] for a, count in usage.items()):
            continue
        value = sum(value for _, value in assignment)
        best = value if best is None else min(best, value)
    return best


@pytest.mark.parametrize("seed", range(40))
def test_matches_exhaustive_oracle(scenario, seed):
    rng = random.Random(seed)
    data = scenario("feasible_capacity")
    data["tasks"] = [deepcopy(data["tasks"][0]) for _ in range(rng.randint(1, 3))]
    for index, task in enumerate(data["tasks"]):
        task["task_id"] = f"t{index}"
        task["fault_tolerance"] = rng.randint(0, 1)
        task["allowed_modes"] = ["cft", "bft"] if task["fault_tolerance"] else ["direct", "cft", "bft"]
        task["budget"] = rng.randint(10, 80)
    for agent in data["agents"]:
        agent["available_slots"] = rng.randint(0, 1)
        agent["modes"] = rng.sample(["direct", "cft", "bft"], rng.randint(1, 3))
        if rng.random() < 0.15:
            agent["skills"] = []
    data["quotes"] = [dict(task_id=t["task_id"], agent_id=a["agent_id"], version=1,
                           compute_cost=rng.randint(0, 20), communication_costs={"cft": rng.randint(0, 3), "bft": rng.randint(0, 5)},
                           execution_ms=100, expires_at="2026-09-28T12:01:00Z")
                      for t in data["tasks"] for a in data["agents"]]
    for agent in data["agents"]:
        agent["location"] = {"latitude": rng.uniform(0, 0.001), "longitude": rng.uniform(0, 0.001)}
    data["config"]["lambda"] = {"numerator": rng.randint(0, 10), "denominator": rng.randint(1, 10)}
    snapshot = parse_scenario(data)
    expected = exhaustive_objective(snapshot)
    result = plan_snapshot(snapshot)
    if expected is None:
        assert result.planning_status == "INFEASIBLE"
    else:
        assert result.planning_status == "PLANNED", result
        assert result.solver.plan.objective.scaled_total == expected
        assert result.validation.valid


def test_lambda_changes_committee(scenario):
    data = scenario("bft_f1")
    data["tasks"][0].update(allowed_modes=["cft"])
    for q in data["quotes"]:
        q["compute_cost"] = 1 if q["agent_id"] == "a1" else 5
    data["agents"][0]["location"] = {"latitude": 1, "longitude": 1}
    data["config"]["lambda"] = {"numerator": 0, "denominator": 1}
    cheap = plan_snapshot(parse_scenario(data)).solver.plan.selected[0]
    assert "a1" in cheap.members
    data["config"]["lambda"] = {"numerator": 1, "denominator": 1}
    local = plan_snapshot(parse_scenario(data)).solver.plan.selected[0]
    assert "a1" not in local.members
    assert local.total_cost > cheap.total_cost and local.diameter < cheap.diameter


def test_expensive_alternate_preserved_for_capacity(scenario):
    data = scenario("direct")
    extra = deepcopy(data["tasks"][0])
    extra["task_id"] = "task-2"
    data["tasks"].append(extra)
    for q in data["quotes"]:
        q["compute_cost"] = 1 if q["agent_id"] == "a1" else 10
    extra_quote = deepcopy(data["quotes"][0])
    extra_quote["task_id"] = "task-2"
    data["quotes"].append(extra_quote)  # Only a1 quotes task-2.
    result = plan_snapshot(parse_scenario(data))
    assert result.planning_status == "PLANNED"
    assert {c.task_id: c.members for c in result.solver.plan.selected} == {"task-1": ("a2",), "task-2": ("a1",)}


def test_actual_zero_time_limit_is_unresolved(scenario):
    data = scenario("feasible_capacity")
    data["config"]["solver_time_limit_ms"] = 0
    result = plan_snapshot(parse_scenario(data))
    assert result.planning_status == "UNRESOLVED"
    assert result.solver.status == "NO_SOLUTION_LIMIT"
    assert result.solver.plan is None
    assert not result.accepted


@pytest.mark.parametrize("native,incumbent,expected", [
    ("optimal", True, "OPTIMAL"), ("infeasible", False, "INFEASIBLE"),
    ("timelimit", True, "FEASIBLE_LIMIT"), ("timelimit", False, "NO_SOLUTION_LIMIT"),
    ("gaplimit", True, "FEASIBLE_LIMIT"), ("inforunbd", False, "ERROR"),
    ("unknown", False, "ERROR"), ("optimal", False, "ERROR"),
])
def test_status_mapping(native, incumbent, expected):
    assert map_status(native, incumbent) == expected


def test_limited_incumbent_requires_acceptance(scenario):
    snapshot = parse_scenario(scenario())
    class LimitedSolver:
        def solve(self, snapshot, generation, model_path=None):
            selected = tuple(r.candidates[0] for r in generation.reports)
            incumbent = AssignmentPlan(snapshot.snapshot_id, selected, objective(selected, snapshot.config))
            return SolveResult("FEASIBLE_LIMIT", "timelimit", incumbent)
    result = plan(snapshot, LimitedSolver())
    assert result.planning_status == "UNRESOLVED" and not result.accepted
    assert result.validation.valid
    snapshot = replace(snapshot, config=replace(snapshot.config, accept_feasible=True))
    result = plan(snapshot, LimitedSolver())
    assert result.planning_status == "PLANNED" and result.accepted


def test_numeric_range_guard(scenario):
    data = scenario("direct")
    data["tasks"][0]["budget"] = 10**16
    for q in data["quotes"]:
        q["compute_cost"] = 10**15
    result = plan_snapshot(parse_scenario(data))
    assert result.planning_status == "ERROR"
    assert "scaled objective range" in result.reason


def test_incomplete_generation_rejected_by_adapter(scenario):
    snapshot = parse_scenario(scenario())
    generation = replace(generate(snapshot), candidate_search_complete=False)
    result = ScipSolver().solve(snapshot, generation)
    assert result.status == "ERROR"


@pytest.mark.parametrize("field,value", [
    ("total_cost", 0), ("compute_cost", 0), ("communication_cost", 0), ("diameter", 0),
    ("latency_ms", 0), ("scaled_objective", 0), ("candidate_id", "fake"),
    ("quote_references", ()), ("members", ("a1", "a1", "a2", "a3")),
    ("members", ("a1", "a2", "a3", "absent")), ("f", 0), ("mode", Mode.DIRECT),
])
def test_validator_rejects_corrupt_candidates(scenario, field, value):
    snapshot = parse_scenario(scenario())
    good = plan_snapshot(snapshot).solver.plan
    bad = replace(good, selected=(replace(good.selected[0], **{field: value}),))
    assert not validate_plan(bad, snapshot).valid


def test_validator_checks_coverage_snapshot_objective_and_capacity(scenario):
    snapshot = parse_scenario(scenario())
    good = plan_snapshot(snapshot).solver.plan
    assert not validate_plan(replace(good, selected=()), snapshot).valid
    assert not validate_plan(replace(good, selected=good.selected * 2), snapshot).valid
    assert not validate_plan(replace(good, snapshot_id="wrong"), snapshot).valid
    assert not validate_plan(replace(good, objective=replace(good.objective, scaled_total=0)), snapshot).valid
    snapshot = replace(snapshot, agents=(replace(snapshot.agents[0], available_slots=0),) + snapshot.agents[1:])
    report = validate_plan(good, snapshot)
    assert "a1:CAPACITY_EXCEEDED" in report.errors


def test_invalid_incumbent_never_accepted(scenario):
    snapshot = parse_scenario(scenario())
    class BadSolver:
        def solve(self, snapshot, generation, model_path=None):
            return SolveResult("OPTIMAL", "optimal", AssignmentPlan(snapshot.snapshot_id, (), objective((), snapshot.config)))
    result = plan(snapshot, BadSolver())
    assert result.planning_status == "ERROR" and not result.accepted
    assert result.reason == "PLAN_VALIDATION_FAILED"
