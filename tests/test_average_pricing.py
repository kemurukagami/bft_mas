"""The default cost model, `protocols-average-v1` (DECISIONS DEC-102, DEC-103): the fault-free path of propose, amend,
rate (CFT, DESIGN.md 9.8) and rank, then agree (BFT, 9.7), with checks and rankings from the quotes, plus the expected
cost of amendment rounds and changes of leader at configured rates. The estimators, the validator and the test oracle
compute it independently; the bounded search stays exact per task."""

from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
import random

import pytest

from bft_mas.bootstrap import plan_snapshot
from bft_mas.candidates import generate
from bft_mas.domain import InputError, Mode
from bft_mas.estimators import ProtocolEstimators
from bft_mas.interfaces.scenario import parse_scenario
from bft_mas.interfaces.simulation import parse_simulation
from bft_mas.simulation import run_plan
import oracle
from scenarios import as_simulation, at, judged, large_scenario, random_scenario, region_records

RATES = [(0, 0), (1000, 0), (0, 1000), (333, 250), (7, 999)]


def random_snapshot(scenario, seed, rates=(0, 0)):
    """Seven agents over three regions with random metric tables, prices, run and judgment times."""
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
                           execution_ms=rng.choice([100, 300, 500]), expires_at="2026-09-28T12:01:00Z",
                           check_ms=rng.choice([10, 40, 90]), check_cost=rng.randint(0, 9),
                           ranking_ms=rng.choice([20, 60, 150]), ranking_cost=rng.randint(0, 9))
                      for t in data["tasks"] for a in data["agents"]]
    data["config"]["agreement_ms"] = {"direct": {"0": 0}, "cft": {"0": 20, "1": 50, "2": 80, "3": 110},
                                      "bft": {"0": 40, "1": 100, "2": 160}}
    data["config"]["amendment_permille"], data["config"]["leader_change_permille"] = rates
    return parse_scenario(data), rng


@pytest.mark.parametrize("seed", range(25))
def test_estimates_match_the_oracle_for_every_leader(scenario, seed):
    snapshot, rng = random_snapshot(scenario, seed, RATES[seed % len(RATES)])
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
            assert got.total_cost >= got.actual_total_cost                 # the budgeted cost never falls below


def test_example_figures(scenario):
    # cft_f1: one region, 1 credit and 2 ms a message, a 500 ms run for 10 credits, 200 ms checks for 4 credits.
    snapshot = parse_scenario(scenario("cft_f1"))
    e = ProtocolEstimators(snapshot).estimate(snapshot.tasks[0], ("a1", "a2", "a3"), Mode.CFT, "a1")
    # the run and two checks, orchestration 2 + 3 x 2, five messages to each follower, the answer
    assert (e.compute_cost, e.orchestration_cost, e.agreement_cost, e.result_cost) == (18, 8, 10, 1)
    assert (e.total_cost, e.actual_total_cost) == (37, 37)
    # setup, dispatch, the run, a ballot, check and verdict, the store and acknowledgement, the answer, processing
    assert e.latency_ms == 10 + 2 + 500 + (2 + 200 + 2) + 2 * 2 + 2 + 50 == 772
    # bft_f1: every member runs and ranks (200 ms, 4 credits)
    snapshot = parse_scenario(scenario("bft_f1"))
    e = ProtocolEstimators(snapshot).estimate(snapshot.tasks[0], ("a1", "a2", "a3", "a4"), Mode.BFT, "a1")
    assert (e.total_cost, e.actual_total_cost, e.latency_ms) == (127, 109, 832)


@pytest.mark.parametrize("rates,planned,actual", [
    ((1000, 0), 37 + 22, 37 + 20),      # every amendment round: the leader ranks (4); each follower's (2n - 1)
                                        # links and ranking, 5 + 4; exactly, four versions, 2 + 2 requests and
                                        # rankings, three rankings of 4
    ((0, 1000), 37 + 31, 37 + 31),      # every change of leader: the run and the answer (11); each follower's
                                        # takeover request, five messages and check, 6 + 4
    ((500, 0), 37 + 12, 37 + 10),       # half of them: each share rounded up, 2 + 5 + 5; the exact 20 halved once
])
def test_rates_on_cft_f1(scenario, rates, planned, actual):
    data = scenario("cft_f1")
    data["config"]["amendment_permille"], data["config"]["leader_change_permille"] = rates
    for quote in data["quotes"]:
        quote.update(ranking_ms=200, ranking_cost=4)
    snapshot = parse_scenario(data)
    e = ProtocolEstimators(snapshot).estimate(snapshot.tasks[0], ("a1", "a2", "a3"), Mode.CFT, "a1")
    assert (e.total_cost, e.actual_total_cost, e.latency_ms) == (planned, actual, 772)    # the time is unchanged


def test_a_change_of_primary_on_bft_f1(scenario):
    data = scenario("bft_f1")
    data["config"]["leader_change_permille"] = 1000
    snapshot = parse_scenario(data)
    e = ProtocolEstimators(snapshot).estimate(snapshot.tasks[0], ("a1", "a2", "a3", "a4"), Mode.BFT, "a1")
    # the view change and the new view's phases: 6 x (n - 1) links per follower budgeted, 6 x 6 pairs exactly
    assert (e.total_cost, e.actual_total_cost) == (127 + 54, 109 + 36)


def test_zero_fault_tolerance(scenario):
    data = scenario("direct")
    data["tasks"][0]["allowed_modes"] = ["direct", "cft", "bft"]
    for quote in data["quotes"]:
        quote.update(ranking_ms=200, ranking_cost=4)
    candidates = generate(parse_scenario(data)).reports[0].candidates
    for agent in ("a1", "a2"):
        own = {c.mode: c for c in candidates if c.members == (agent,)}
        assert own[Mode.DIRECT].total_cost == own[Mode.CFT].total_cost            # one member: no checks
        assert own[Mode.BFT].total_cost == own[Mode.DIRECT].total_cost + 4         # but it ranks its own output


def wide(data, rng, rates=(0, 0)):
    """Budgets and deadlines that bind some of the time; optional rates."""
    for task in data["tasks"]:
        task["budget"] = rng.randint(30, 400)
        task["deadline_at"] = rng.choice(["2026-09-28T12:00:00.400Z", "2026-09-28T12:00:00.600Z",
                                          "2026-09-28T12:00:00.800Z", "2026-09-28T12:00:01.500Z"])
    data["config"]["amendment_permille"], data["config"]["leader_change_permille"] = rates
    return data


@pytest.mark.parametrize("seed", range(60))
def test_bounded_search_matches_the_oracle_per_task(scenario, seed):
    rng = random.Random(seed + 1000)
    data = wide(random_scenario(scenario, seed), rng, RATES[seed % len(RATES)])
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
    data = wide(random_scenario(scenario, seed), random.Random(seed + 2000), RATES[seed % len(RATES)])
    data["config"]["search"] = "exact"
    snapshot = parse_scenario(data)
    result = plan_snapshot(snapshot)
    expected = oracle.exhaustive_plan_cost(snapshot)
    if expected is None:
        assert result.planning_status == "INFEASIBLE"
    else:
        assert result.planning_status == "PLANNED" and result.validation.valid
        assert result.solver.plan.objective.planned_cost == expected


@pytest.mark.parametrize("modes,rates", [(("cft",), (0, 0)), (("bft",), (0, 0)), (("cft", "bft"), (250, 125))])
def test_deadline_caps_match_enumeration_on_a_larger_batch(scenario, modes, rates):
    """Binding deadlines make the bounded search cap the leader's radius, then the leader's run (CFT) or the slowest
    ranking (BFT); each task's cheapest committee must still equal exact enumeration's."""
    data = large_scenario(scenario, agents=14, tasks=4, f=1, regions=4, seed=7, modes=modes)
    for quote in data["quotes"]:                       # judgment times that vary, so that the second caps matter
        quote["check_ms"] = 5 + 37 * (int(quote["agent_id"][1:]) % 5)
        quote["ranking_ms"] = 10 + 61 * (int(quote["agent_id"][1:]) % 4)
    data["config"]["amendment_permille"], data["config"]["leader_change_permille"] = rates
    for task in data["tasks"]:
        task["deadline_at"], task["budget"] = "2026-09-28T12:01:00Z", 100_000
    loose = parse_scenario(data)
    loose = replace(loose, config=replace(loose.config, search="exact"))
    latencies = {r.task_id: sorted(c.latency_ms for c in r.candidates) for r in generate(loose).reports}
    for task in data["tasks"]:                         # a deadline that about a third of the committees meet
        ms = latencies[task["task_id"]][len(latencies[task["task_id"]]) // 3]
        task["deadline_at"] = (loose.planning_time + timedelta(milliseconds=ms)).isoformat().replace("+00:00", "Z")
    data["config"]["search"] = "bounded"
    snapshot = parse_scenario(data)
    exact = generate(replace(snapshot, config=replace(snapshot.config, search="exact")))
    assert exact.status == "COMPLETE"
    rejected = sum(n for report in exact.reports for reason, n in report.group_rejections if "DEADLINE" in reason)
    assert rejected > 0                                # the deadlines bind
    for full, pool in zip(exact.reports, generate(snapshot).reports):
        assert min(c.total_cost for c in pool.candidates) == min(c.total_cost for c in full.candidates)


def protocols_envelope(planning):
    """A simulation envelope that runs both protocols with checks and rankings no longer than any quote's, and time
    limits too long to end a wait in a fault-free run."""
    data = as_simulation(planning)
    data["simulation"].update(
        agreement_backend="protocols-sim-v1",
        rank_pbft={"ranking_ms": 20, "output_wait_ms": 60_000, "ranking_wait_ms": 60_000, "view_timeout_ms": 60_000},
        propose_amend_rate={"check_ms": 20, "ranking_ms": 20, "leader_wait_ms": 60_000, "ballot_wait_ms": 60_000,
                            "ranking_wait_ms": 60_000, "store_wait_ms": 60_000})
    return data


def test_fault_free_protocol_runs_decide_within_their_estimates(scenario):
    """The protocols as simulated never decide later than the default model's estimate of their fault-free path."""
    dispatched = 0
    for seed in range(40):
        sim = parse_simulation(protocols_envelope(random_scenario(scenario, seed)))
        planning = plan_snapshot(sim.planning)
        if not planning.accepted:
            continue
        dispatched += 1
        result = run_plan(sim, planning.solver.plan)
        assert result.run_status == "COMPLETED", seed
        estimates = {c.task_id: c.latency_ms for c in planning.solver.plan.selected}
        for t in result.tasks:
            assert t["decided_at_us"] <= estimates[t["task_id"]] * 1000, (seed, t["task_id"])
    assert dispatched >= 20


@pytest.mark.parametrize("change,path", [
    (lambda d: d["config"].update(amendment_permille=1001), "config.amendment_permille"),
    (lambda d: d["config"].update(cost_model="textbook-v1", leader_change_permille=5), "config.leader_change_permille"),
    (lambda d: d["config"].update(cost_model="protocols-worst-v1", amendment_permille=5), "config.amendment_permille"),
    (lambda d: d["quotes"][0].pop("ranking_cost"), "quotes[0]"),
    (lambda d: [q.pop("ranking_ms") or q.pop("ranking_cost") for q in d["quotes"]], "quotes[0]"),
])
def test_input_rules(scenario, change, path):
    data = scenario("bft_f1")
    change(data)
    with pytest.raises(InputError) as error:
        parse_scenario(data)
    assert error.value.path == path


def test_checks_are_required_only_where_a_committee_checks(scenario):
    data = scenario("cft_f1")
    for quote in data["quotes"]:
        quote.pop("check_ms"), quote.pop("check_cost")
    with pytest.raises(InputError, match="check_ms"):
        parse_scenario(data)
    data["tasks"][0]["fault_tolerance"] = 0            # a single CFT member checks nothing
    data["config"]["agreement_ms"]["cft"]["0"] = 20
    parse_scenario(data)
    data = scenario("cft_f1")
    data["config"]["amendment_permille"] = 10          # an amendment round needs rankings
    with pytest.raises(InputError, match="ranking_ms"):
        parse_scenario(data)
    data["config"]["cost_model"], data["config"]["amendment_permille"] = "textbook-v1", 0
    for quote in data["quotes"]:
        quote.pop("check_ms"), quote.pop("check_cost")
    parse_scenario(data)                               # the legacy model needs no judgments


def test_judged_builder_keeps_the_other_draws(scenario):
    plain = deepcopy(random_scenario(scenario, 3))
    assert all({"check_ms", "ranking_ms"} <= set(q) for q in plain["quotes"])
    again = judged([dict(q) for q in plain["quotes"]], 3)
    assert again == plain["quotes"]
