from dataclasses import replace

import pytest

from bft_mas.application import plan
from bft_mas.candidates import generate
from bft_mas.domain import Mode
from bft_mas.interfaces.scenario import parse_scenario


def test_bft_fixture(scenario):
    result = generate(parse_scenario(scenario()))
    assert result.candidate_search_complete
    assert result.estimated_groups == 1
    candidate, = result.reports[0].candidates
    assert candidate.members == ("a1", "a2", "a3", "a4")
    assert (candidate.compute_cost, candidate.communication_cost, candidate.total_cost) == (40, 12, 52)
    assert (candidate.latency_ms, candidate.diameter) == (710, 334)
    assert candidate.scaled_objective == 52334


def test_collective_skills_are_insufficient(scenario):
    data = scenario("cft_f1")
    data["skills"] = ["x", "y"]
    data["tasks"][0]["required_skills"] = ["x", "y"]
    for index, agent in enumerate(data["agents"]):
        agent["skills"] = ["x" if index % 2 else "y"]
    report = generate(parse_scenario(data)).reports[0]
    assert not report.candidates
    assert dict(report.agent_rejections)["cft:MISSING_SKILLS"] == 3


@pytest.mark.parametrize("budget,finish,candidates,reason", [
    (52, "2026-09-28T12:00:00.710Z", 1, None),
    (51, "2026-09-28T12:00:00.710Z", 0, "bft:OVER_BUDGET"),
    (52, "2026-09-28T12:00:00.709Z", 0, "bft:DEADLINE_IMPOSSIBLE"),
])
def test_budget_deadline_boundaries(scenario, budget, finish, candidates, reason):
    data = scenario()
    data["tasks"][0].update(budget=budget, deadline_at=finish)
    report = generate(parse_scenario(data)).reports[0]
    assert len(report.candidates) == candidates
    if reason:
        assert dict(report.group_rejections)[reason] == 1


def test_zero_f_retains_distinct_modes(scenario):
    data = scenario("direct")
    data["tasks"][0]["allowed_modes"] = ["direct", "cft", "bft"]
    result = generate(parse_scenario(data))
    candidates = result.reports[0].candidates
    assert len(candidates) == 6
    assert {c.mode for c in candidates} == set(Mode)
    assert len({c.candidate_id for c in candidates}) == 6
    assert all(c.diameter == 0 and len(c.members) == 1 for c in candidates)


@pytest.mark.parametrize("field,value,reason", [
    ("available", False, "UNAVAILABLE"),
    ("last_heartbeat", "2026-09-28T11:58:59Z", "STALE_HEARTBEAT"),
    ("modes", ["direct"], "UNSUPPORTED_MODE"),
    ("executors", ["different-v1"], "UNSUPPORTED_EXECUTOR"),
    ("result_policies", ["different-v1"], "UNSUPPORTED_RESULT_POLICY"),
])
def test_agent_exclusions(scenario, field, value, reason):
    data = scenario()
    data["agents"][0][field] = value
    report = generate(parse_scenario(data)).reports[0]
    assert not report.candidates
    assert dict(report.agent_rejections)[f"bft:{reason}"] == 1


@pytest.mark.parametrize("change,reason", [("remove", "MISSING_QUOTE"), ("expire", "EXPIRED_QUOTE"),
                                          ("price", "MISSING_COMMUNICATION_QUOTE")])
def test_quote_exclusions(scenario, change, reason):
    data = scenario()
    if change == "remove":
        data["quotes"].pop()
    elif change == "expire":
        data["quotes"][0]["expires_at"] = data["planning_time"]
    else:
        del data["quotes"][0]["communication_costs"]["bft"]
    report = generate(parse_scenario(data)).reports[0]
    assert not report.candidates
    assert dict(report.agent_rejections)[f"bft:{reason}"] == 1


def test_unknown_topology_and_singleton(scenario):
    data = scenario()
    snapshot = parse_scenario(data)
    report = generate(replace(snapshot, distances=snapshot.distances[:-1])).reports[0]
    assert not report.candidates
    assert dict(report.group_rejections)["bft:UNKNOWN_TOPOLOGY"] == 1
    data = scenario("direct")
    snapshot = replace(parse_scenario(data), distances=())
    candidates = generate(snapshot).reports[0].candidates
    assert len(candidates) == 2
    assert all(c.communication_cost == 0 for c in candidates)


def test_generation_limit_precedes_enumeration_and_solver(scenario, monkeypatch):
    data = scenario("feasible_capacity")
    data["config"]["generation_limit"] = 9  # Five BFT groups and five direct groups.
    snapshot = parse_scenario(data)

    def forbidden(*args, **kwargs):
        pytest.fail("generation limit must stop before enumeration/solver")

    monkeypatch.setattr("bft_mas.candidates.combinations", forbidden)
    class ForbiddenSolver:
        solve = forbidden
    result = plan(snapshot, ForbiddenSolver())
    assert result.planning_status == "GENERATION_LIMIT"
    assert result.solver is None
    assert result.generation.estimated_groups == 10
    assert not result.generation.candidate_search_complete
    assert all(not report.candidates for report in result.generation.reports)


def test_generation_limit_equality_and_stable_ids(scenario):
    snapshot = parse_scenario(scenario("feasible_capacity"))
    snapshot = replace(snapshot, config=replace(snapshot.config, generation_limit=10))
    first = generate(snapshot)
    assert first.candidate_search_complete and first.estimated_groups == 10
    assert first.reports == generate(snapshot).reports


def test_capacity_zero_is_a_solver_constraint(scenario):
    data = scenario()
    data["agents"][0]["available_slots"] = 0
    assert len(generate(parse_scenario(data)).reports[0].candidates) == 1
