from copy import deepcopy
from dataclasses import replace

import pytest

from bft_mas.application import plan
from bft_mas.bootstrap import plan_snapshot
from bft_mas.candidates import generate
from bft_mas.domain import AssignmentPlan, Mode, SolveResult, objective
from bft_mas.interfaces.scenario import parse_scenario
from bft_mas.optimization.scip import ScipSolver, map_status
from bft_mas.optimization.validator import validate_plan
import oracle
from scenarios import at, random_scenario


@pytest.mark.parametrize("name,status,planned,actual", [
    ("direct", "PLANNED", 15, 15), ("cft_f1", "PLANNED", 37, 37), ("bft_f1", "PLANNED", 127, 109),
    ("infeasible_capacity", "INFEASIBLE", None, None), ("feasible_capacity", "PLANNED", 151, 133)])
def test_acceptance_examples(scenario, name, status, planned, actual):
    result = plan_snapshot(parse_scenario(scenario(name)))
    assert result.planning_status == status, result
    if planned is not None:
        assert result.solver.status == "OPTIMAL"
        assert result.solver.plan.objective.planned_cost == planned
        assert result.solver.plan.objective.actual_cost == actual
        assert result.validation.valid and result.accepted
        assert result.solver.gap == 0
        assert result.solver.bound == pytest.approx(planned, rel=0, abs=1e-7)
    else:
        assert result.reason == "BATCH_CAPACITY_INFEASIBLE"
        assert result.solver.status == "INFEASIBLE"


def test_examples_have_a_unique_best_plan(scenario):
    """Membership and leaders of the examples do not depend on the solver's tie-breaking."""
    plan = plan_snapshot(parse_scenario(scenario("feasible_capacity"))).solver.plan
    assert {c.task_id: (c.members, c.leader) for c in plan.selected} == {
        "task-1": (("a1", "a2", "a3", "a4"), "a1"), "task-2": (("a5",), "a5")}
    plan = plan_snapshot(parse_scenario(scenario("direct"))).solver.plan
    assert plan.selected[0].members == ("a1",)


@pytest.mark.parametrize("seed", range(40))
def test_matches_exhaustive_oracle(scenario, seed):
    snapshot = parse_scenario(random_scenario(scenario, seed))
    expected = oracle.exhaustive_plan_cost(snapshot)
    result = plan_snapshot(snapshot)
    if expected is None:
        assert result.planning_status == "INFEASIBLE"
    else:
        assert result.planning_status == "PLANNED", result
        assert result.solver.plan.objective.planned_cost == expected
        assert result.validation.valid
        # Among equal-cost plans, the planner returns the one that is first by rule.
        assert result.solver.tie_break == "LEXICOGRAPHIC"
        assert {c.task_id: (c.mode, c.members) for c in result.solver.plan.selected} == oracle.lexicographic_optimum(snapshot)


def test_message_price_changes_committee(scenario):
    """A cheap agent in another region is worth choosing only while messages to it are cheap."""
    data = scenario("bft_f1")
    data["tasks"][0].update(allowed_modes=["cft"])
    data["agents"][3]["location"] = at("west")
    for q in data["quotes"]:
        q["compute_cost"] = 1 if q["agent_id"] == "a4" else 10
        q.update(check_ms=200, check_cost=4)
    data["network"]["links"][1].update(message_price=1)            # east-west as cheap as a local message
    cheap = plan_snapshot(parse_scenario(data)).solver.plan.selected[0]
    assert "a4" in cheap.members
    data["network"]["links"][1].update(message_price=4)
    local = plan_snapshot(parse_scenario(data)).solver.plan.selected[0]
    assert local.members == ("a1", "a2", "a3")
    assert local.compute_cost > cheap.compute_cost and local.communication_cost < 21 + cheap.communication_cost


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
            incumbent = AssignmentPlan(snapshot.snapshot_id, selected, objective(selected))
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
    assert "objective range" in result.reason


def test_incomplete_generation_rejected_by_adapter(scenario):
    snapshot = parse_scenario(scenario())
    generation = replace(generate(snapshot), candidate_search_complete=False)
    result = ScipSolver().solve(snapshot, generation)
    assert result.status == "ERROR"


@pytest.mark.parametrize("field,value", [
    ("total_cost", 0), ("compute_cost", 0), ("orchestration_cost", 0), ("agreement_cost", 0),
    ("result_cost", 0), ("communication_cost", 0), ("actual_agreement_cost", 0), ("actual_total_cost", 0),
    ("latency_ms", 0), ("leader", "a2"), ("leader", "absent"), ("candidate_id", "fake"),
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
    assert not validate_plan(replace(good, objective=replace(good.objective, planned_cost=0)), snapshot).valid
    assert not validate_plan(replace(good, objective=replace(good.objective, actual_cost=0)), snapshot).valid
    snapshot = replace(snapshot, agents=(replace(snapshot.agents[0], available_slots=0),) + snapshot.agents[1:])
    report = validate_plan(good, snapshot)
    assert "a1:CAPACITY_EXCEEDED" in report.errors


def test_validator_recomputes_costs_from_the_network(scenario):
    data = scenario()
    data["tasks"][0]["budget"] = 1000                              # keep the dearer network within budget
    snapshot = parse_scenario(data)
    good = plan_snapshot(snapshot).solver.plan
    links = snapshot.network.links
    dearer = replace(snapshot.network, links=(replace(links[0], message_price=2),) + links[1:])
    report = validate_plan(good, replace(snapshot, network=dearer))
    assert "task-1:CANDIDATE_METADATA_MISMATCH" in report.errors
    slower = replace(snapshot.network, links=(replace(links[0], latency_ms=3),) + links[1:])
    assert "task-1:CANDIDATE_METADATA_MISMATCH" in validate_plan(good, replace(snapshot, network=slower)).errors
    missing = replace(snapshot.network, links=links[1:])           # an internally built snapshot may lack a link
    assert "task-1:NETWORK_INCOMPLETE" in validate_plan(good, replace(snapshot, network=missing)).errors


def test_validator_recomputes_regions_from_coordinates(scenario):
    snapshot = parse_scenario(scenario())
    good = plan_snapshot(snapshot).solver.plan
    moved = replace(snapshot.agents[0], region="west")              # the stored region disagrees with the location
    report = validate_plan(good, replace(snapshot, agents=(moved,) + snapshot.agents[1:]))
    assert "task-1:REGION_MISMATCH" in report.errors
    report = validate_plan(good, replace(snapshot, network=replace(snapshot.network, orchestrator_region="west")))
    assert "task-1:REGION_MISMATCH" in report.errors
    report = validate_plan(good, replace(snapshot, tasks=(replace(snapshot.tasks[0], client_region="west"),)))
    assert "task-1:REGION_MISMATCH" in report.errors


def test_invalid_incumbent_never_accepted(scenario):
    snapshot = parse_scenario(scenario())
    class BadSolver:
        def solve(self, snapshot, generation, model_path=None):
            return SolveResult("OPTIMAL", "optimal", AssignmentPlan(snapshot.snapshot_id, (), objective(())))
    result = plan(snapshot, BadSolver())
    assert result.planning_status == "ERROR" and not result.accepted
    assert result.reason == "PLAN_VALIDATION_FAILED"
