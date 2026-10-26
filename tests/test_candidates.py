from dataclasses import replace

import pytest

from bft_mas.application import plan
from bft_mas.candidates import generate
from bft_mas.domain import Mode
from bft_mas.interfaces.scenario import parse_scenario
from scenarios import at


def test_bft_fixture(scenario):
    result = generate(parse_scenario(scenario()))
    assert result.candidate_search_complete
    assert result.estimated_groups == 1
    candidate, = result.reports[0].candidates
    assert candidate.members == ("a1", "a2", "a3", "a4") and candidate.leader == "a1"
    # One region, 1 credit and 2 ms a message. Every member runs (10) and ranks (4); orchestration 2 + 4 x 2; the
    # members' messages are budgeted through the primary at (6n - 5) x 3 = 57 and cost 6 x 6 pairs + 3 = 39 exactly;
    # four replies.
    assert (candidate.compute_cost, candidate.orchestration_cost, candidate.agreement_cost,
            candidate.result_cost) == (56, 10, 57, 4)
    assert (candidate.communication_cost, candidate.total_cost) == (71, 127)
    assert (candidate.actual_agreement_cost, candidate.actual_total_cost) == (39, 109)
    # setup, dispatch and run, the slowest ranking, nine hops of the primary's radius, the reply, processing
    assert candidate.latency_ms == 10 + (2 + 500) + 200 + 9 * 2 + 2 + 100 == 832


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
    (127, "2026-09-28T12:00:00.832Z", 1, None),
    (126, "2026-09-28T12:00:00.832Z", 0, "bft:OVER_BUDGET"),
    (127, "2026-09-28T12:00:00.831Z", 0, "bft:DEADLINE_IMPOSSIBLE"),
])
def test_budget_deadline_boundaries(scenario, budget, finish, candidates, reason):
    data = scenario()
    data["tasks"][0].update(budget=budget, deadline_at=finish)
    report = generate(parse_scenario(data)).reports[0]
    assert len(report.candidates) == candidates
    if reason:
        assert dict(report.group_rejections) == {reason: 1}


def split_committee(scenario, **task):
    """CFT committee with a1 near the client and orchestrator (east) and a2, a3 in the west."""
    data = scenario("cft_f1")
    data["agents"][1]["location"] = data["agents"][2]["location"] = at("west")
    data["tasks"][0].update(task)
    return generate(parse_scenario(data)).reports[0]


def test_leader_is_the_cheapest_that_qualifies(scenario):
    # Leading from the west costs 67: a run and two checks (18), orchestration 20, five messages to each follower
    # (4 + 1) x 5, the answer 4. Leading from the east costs 79: two dear follower links, (4 + 4) x 5, but a cheap
    # answer. The western leader's path is slower: 10 + 40 + 500 + (2 x 40 + 200) + 2 x 40 + 40 + 50 = 1,000 ms.
    candidate, = split_committee(scenario).candidates
    assert (candidate.leader, candidate.total_cost, candidate.latency_ms) == ("a2", 67, 1000)
    # A deadline the western leader misses leaves the dearer eastern leader: 10 + 2 + 500 + 280 + 80 + 2 + 50.
    candidate, = split_committee(scenario, deadline_at="2026-09-28T12:00:00.950Z").candidates
    assert (candidate.leader, candidate.total_cost, candidate.latency_ms) == ("a1", 79, 924)


def test_group_rejection_reasons(scenario):
    late = "2026-09-28T12:00:00.950Z"
    report = split_committee(scenario, deadline_at=late, budget=70)    # cheap leader too slow, fast leader too dear
    assert not report.candidates and dict(report.group_rejections) == {"cft:NO_FEASIBLE_LEADER": 1}
    report = split_committee(scenario, deadline_at="2026-09-28T12:00:00.700Z", budget=60)
    assert dict(report.group_rejections) == {"cft:OVER_BUDGET": 1, "cft:DEADLINE_IMPOSSIBLE": 1}


def test_zero_f_retains_distinct_modes(scenario):
    data = scenario("direct")
    data["tasks"][0]["allowed_modes"] = ["direct", "cft", "bft"]
    for quote in data["quotes"]:                       # a lone BFT member still ranks its own output
        quote.update(ranking_ms=200, ranking_cost=4)
    result = generate(parse_scenario(data))
    candidates = result.reports[0].candidates
    assert len(candidates) == 6
    assert {c.mode for c in candidates} == set(Mode)
    assert len({c.candidate_id for c in candidates}) == 6
    assert all(len(c.members) == 1 and c.leader == c.members[0] for c in candidates)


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


@pytest.mark.parametrize("change,reason", [("remove", "MISSING_QUOTE"), ("expire", "EXPIRED_QUOTE")])
def test_quote_exclusions(scenario, change, reason):
    data = scenario()
    if change == "remove":
        data["quotes"].pop()
    else:
        data["quotes"][0]["expires_at"] = data["planning_time"]
    report = generate(parse_scenario(data)).reports[0]
    assert not report.candidates
    assert dict(report.agent_rejections)[f"bft:{reason}"] == 1


def test_generation_limit_precedes_enumeration_and_solver(scenario, monkeypatch):
    data = scenario("feasible_capacity")
    data["config"].update(generation_limit=9, search="exact")  # Five BFT groups and five direct groups.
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
