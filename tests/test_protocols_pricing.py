"""The cost model `protocols-worst-v1` (DECISIONS DEC-99, renamed by DEC-103): the planner prices propose, amend, rate (CFT, DESIGN.md 9.8) and
rank, then agree (BFT, 9.7) with the worst case (DEC-63), a check and a ranking priced as a run. The estimators, the
validator and the test oracle compute it independently; the bounded search stays exact per task."""

from dataclasses import replace
import random

import pytest

from bft_mas.bootstrap import plan_snapshot
from bft_mas.candidates import generate
from bft_mas.domain import InputError, Mode, to_data
from bft_mas.estimators import ProtocolEstimators
from bft_mas.interfaces.scenario import parse_scenario
import oracle
from scenarios import at, random_scenario, region_records


def protocols(data):
    data["config"]["cost_model"] = "protocols-worst-v1"
    return data


def random_snapshot(scenario, seed):
    """Seven agents over three regions with random metric tables, prices and run times, priced as protocols."""
    rng = random.Random(seed)
    data = scenario("feasible_capacity")
    position = {"east": 0, "north": rng.randint(0, 6), "west": rng.randint(0, 6)}
    regions = sorted(position)
    data["network"] = {
        "regions": region_records(regions), "orchestrator_location": at(rng.choice(regions)),
        "links": [{"between": [a, b], "message_price": 1 + abs(position[a] - position[b]),
                   "latency_ms": 2 + 10 * abs(position[a] - position[b])}
                  for i, a in enumerate(regions) for b in regions[i:]],
    }
    template = data["agents"][0]
    data["agents"] = [dict(template, agent_id=f"a{i}", public_identity=f"key-{i}", location=at(rng.choice(regions)))
                      for i in range(1, 8)]
    for task in data["tasks"]:
        task["client_location"] = at(rng.choice(regions))
    data["quotes"] = [dict(task_id=t["task_id"], agent_id=a["agent_id"], version=1, compute_cost=rng.randint(0, 20),
                           execution_ms=rng.choice([100, 300, 500]), expires_at="2026-09-28T12:01:00Z")
                      for t in data["tasks"] for a in data["agents"]]
    data["config"]["agreement_ms"] = {"direct": {"0": 0}, "cft": {"0": 20, "1": 50, "2": 80, "3": 110},
                                      "bft": {"0": 40, "1": 100, "2": 160}}
    return parse_scenario(protocols(data)), rng


@pytest.mark.parametrize("seed", range(25))
def test_estimates_match_the_oracle_for_every_leader(scenario, seed):
    snapshot, rng = random_snapshot(scenario, seed)
    estimators = ProtocolEstimators(snapshot)
    agents = [a.agent_id for a in snapshot.agents]
    task = next(t for t in snapshot.tasks if t.task_id == "task-1")
    for mode, f in [(Mode.DIRECT, 0), (Mode.CFT, 0), (Mode.BFT, 0), (Mode.CFT, 1), (Mode.BFT, 1),
                    (Mode.CFT, 2), (Mode.BFT, 2), (Mode.CFT, 3)]:
        t = replace(task, fault_tolerance=f)
        members = tuple(sorted(rng.sample(agents, oracle.SIZE[mode](f))))
        for leader in members:
            got = estimators.estimate(t, members, mode, leader)
            want = oracle.committee(snapshot, t, mode, members, leader)
            assert (got.compute_cost, got.orchestration_cost, got.agreement_cost, got.result_cost) == (
                want["compute"], want["orchestration"], want["agreement"], want["result"]), (mode, f, leader)
            assert (got.total_cost, got.actual_agreement_cost, got.actual_total_cost, got.latency_ms) == (
                want["total"], want["actual_agreement"], want["actual_total"], want["latency"]), (mode, f, leader)
            assert got.total_cost >= got.actual_total_cost                 # the planned worst case never falls below


def test_design_figures(scenario):
    # DESIGN 9.8 on cft_f1 (one region, every message 1 credit, a run 10 credits): with a check and a ranking
    # costing as much as a run, 49 in the normal case and 218 planned for the worst case
    snapshot = parse_scenario(protocols(scenario("cft_f1")))
    task = snapshot.tasks[0]
    e = ProtocolEstimators(snapshot).estimate(task, ("a1", "a2", "a3"), Mode.CFT, "a1")
    assert (e.actual_total_cost, e.total_cost) == (49, 218)
    # one change of leader budgeted, and every check and ranking as long as a 500 ms run: 2 ms links in one region,
    # 10 ms of setup and 50 ms of processing; the dispatch and the reply take the radius once each
    assert e.latency_ms == 10 + 50 + (2 + 2) + 2 * (3 * 500 + 10 * 4) + (2 + 2)
    # DESIGN 9.7 on bft_f1: 93 exact and 171 planned with rankings unpriced; a ranking priced as a run adds 10
    # credits per member to both
    snapshot = parse_scenario(protocols(scenario("bft_f1")))
    e = ProtocolEstimators(snapshot).estimate(snapshot.tasks[0], ("a1", "a2", "a3", "a4"), Mode.BFT, "a1")
    assert (e.actual_total_cost, e.total_cost) == (93 + 40, 171 + 40)


def test_the_worst_case_does_not_fit_the_examples_deadlines(scenario):
    result = plan_snapshot(parse_scenario(protocols(scenario("cft_f1"))))
    assert result.planning_status == "INFEASIBLE"
    data = protocols(scenario("cft_f1"))
    data["tasks"][0].update(deadline_at="2026-09-28T12:00:04Z", budget=300)
    result = plan_snapshot(parse_scenario(data))
    assert result.planning_status == "PLANNED" and result.validation.valid
    assert result.solver.plan.objective.planned_cost == 218


def wide(data, rng):
    """Budgets and deadlines wide enough for the worst case of the protocols."""
    for task in data["tasks"]:
        task["budget"] = rng.randint(100, 1500)
        task["deadline_at"] = rng.choice(["2026-09-28T12:00:01Z", "2026-09-28T12:00:02Z", "2026-09-28T12:00:04Z",
                                          "2026-09-28T12:00:08Z"])
    return protocols(data)


@pytest.mark.parametrize("seed", range(60))
def test_bounded_search_matches_the_oracle_per_task(scenario, seed):
    data = wide(random_scenario(scenario, seed), random.Random(seed + 1000))
    data["config"]["search"] = "bounded"
    snapshot = parse_scenario(data)
    generation = generate(snapshot)
    free = {a.agent_id for a in snapshot.agents if a.available_slots > 0}
    for task, report in zip(snapshot.tasks, generation.reports):
        want = min((cost for _, members, cost in oracle.options(snapshot, task) if set(members) <= free), default=None)
        got = min((c.total_cost for c in report.candidates), default=None)
        assert got == want, task.task_id
    result = plan_snapshot(snapshot)
    expected = oracle.exhaustive_plan_cost(snapshot)
    if result.planning_status == "PLANNED":
        assert result.validation.valid and result.solver.plan.objective.planned_cost >= expected
    elif result.planning_status == "INFEASIBLE":
        assert expected is None


@pytest.mark.parametrize("seed", range(30))
def test_exact_search_finds_the_optimum(scenario, seed):
    data = wide(random_scenario(scenario, seed), random.Random(seed + 2000))
    data["config"]["search"] = "exact"
    snapshot = parse_scenario(data)
    result = plan_snapshot(snapshot)
    expected = oracle.exhaustive_plan_cost(snapshot)
    if expected is None:
        assert result.planning_status == "INFEASIBLE"
    else:
        assert result.planning_status == "PLANNED" and result.validation.valid
        assert result.solver.plan.objective.planned_cost == expected


def test_cost_model_identities(scenario):
    """The default (the average case) is part of the identity; only the legacy model is left out, with absent
    judgments and zero rates, so a scenario that names it hashes as it did before these fields existed."""
    plain = parse_scenario(scenario("bft_f1"))
    named = scenario("bft_f1")
    named["config"]["cost_model"] = "protocols-average-v1"
    assert parse_scenario(named).snapshot_id == plain.snapshot_id
    assert to_data(plain.config)["cost_model"] == "protocols-average-v1"
    legacy = scenario("bft_f1")
    legacy["config"]["cost_model"] = "textbook-v1"
    for quote in legacy["quotes"]:
        for name in ("check_ms", "check_cost", "ranking_ms", "ranking_cost"):
            quote.pop(name, None)
    legacy = parse_scenario(legacy)
    data = to_data(legacy)
    assert "cost_model" not in data["config"] and "amendment_permille" not in data["config"]
    assert all(set(q) == {"task_id", "agent_id", "version", "compute_cost", "execution_ms", "expires_at"}
               for q in data["quotes"])
    worst = parse_scenario(protocols(scenario("bft_f1")))
    assert len({plain.snapshot_id, legacy.snapshot_id, worst.snapshot_id}) == 3


def test_unknown_cost_model(scenario):
    data = scenario("bft_f1")
    data["config"]["cost_model"] = "paxos"
    with pytest.raises(InputError) as error:
        parse_scenario(data)
    assert error.value.path == "config.cost_model"


def test_deadline_caps_match_enumeration_on_a_larger_batch(scenario):
    """Binding deadlines make the bounded search cap the leader's radius with the longest run that still fits; each
    task's cheapest committee must still equal exact enumeration's."""
    from datetime import timedelta
    from scenarios import large_scenario
    data = protocols(large_scenario(scenario, agents=14, tasks=4, f=1, regions=4, seed=7, modes=("cft", "bft")))
    for task in data["tasks"]:
        task["deadline_at"], task["budget"] = "2026-09-28T12:01:00Z", 100_000
    loose = parse_scenario(data)
    loose = replace(loose, config=replace(loose.config, search="exact"))
    latencies = {r.task_id: sorted(c.latency_ms for c in r.candidates) for r in generate(loose).reports}
    for task in data["tasks"]:                           # a deadline that about a third of the committees meet
        ms = latencies[task["task_id"]][len(latencies[task["task_id"]]) // 3]
        task["deadline_at"] = (loose.planning_time + timedelta(milliseconds=ms)).isoformat().replace("+00:00", "Z")
    data["config"]["search"] = "bounded"
    snapshot = parse_scenario(data)
    exact = generate(replace(snapshot, config=replace(snapshot.config, search="exact")))
    assert exact.status == "COMPLETE"
    rejected = sum(n for report in exact.reports for reason, n in report.group_rejections if "DEADLINE" in reason)
    assert rejected > 0                                  # the deadlines bind
    for full, pool in zip(exact.reports, generate(snapshot).reports):
        assert min(c.total_cost for c in pool.candidates) == min(c.total_cost for c in full.candidates)
