"""The stochastic latency model (DECISIONS DEC-38): sampling, input checks, use in runs, and the
replication summary. Every draw is seeded, so the statistical checks are deterministic."""

from copy import deepcopy
from math import exp, log

import pytest

from bft_mas.bootstrap import plan_snapshot
from bft_mas.domain import InputError
from bft_mas.interfaces.simulation import parse_simulation
from bft_mas.simulation import run_plan
from bft_mas.simulation.latency import Sampler, sample, uniform
from bft_mas.simulation.records import Distribution

FIXED_PROFILE = {"name": "fixed", "ttft_ms": 30, "prefill_ms_per_1k_tokens": 20, "tpot_ms": 15,
                 "output_tokens": {"default": {"kind": "fixed", "value": 100}}}


def with_model(data, **model):
    data = deepcopy(data)
    data["simulation"]["latency_model"] = model
    return data


def run(data):
    sim = parse_simulation(data)
    planning = plan_snapshot(sim.planning)
    assert planning.accepted, planning.planning_status
    return run_plan(sim, planning.solver.plan)


def members(result):
    return {m["agent_id"]: m for m in result.attempts[0]["members"]}


# -- sampling ------------------------------------------------------------------------------------

def test_uniform_draws_are_fixed_by_seed_and_label():
    assert uniform(1, "a") == uniform(1, "a")
    assert len({uniform(1, "a"), uniform(2, "a"), uniform(1, "b")}) == 3
    draws = [uniform(0, str(i)) for i in range(20000)]
    assert 0 < min(draws) and max(draws) < 1
    assert abs(sum(draws) / len(draws) - 0.5) < 0.01


@pytest.mark.parametrize("distribution,statistic,expected", [
    (Distribution("exponential", mean=200.0), "mean", 200.0),
    (Distribution("lognormal", median=400.0, sigma=0.5), "median", 400.0),
    (Distribution("mixture", components=((0.25, Distribution("fixed", value=1.0)), (0.75, Distribution("fixed", value=3.0)))),
     "mean", 2.5),
])
def test_distribution_shapes(distribution, statistic, expected):
    values = sorted(sample(distribution, 7, f"draw{i}") for i in range(20000))
    observed = sum(values) / len(values) if statistic == "mean" else values[len(values) // 2]
    assert abs(observed - expected) / expected < 0.03


def test_caps_and_fixed_values():
    capped = Distribution("exponential", mean=1000.0, max=50.0)
    assert max(sample(capped, 0, str(i)) for i in range(2000)) == 50.0
    assert sample(Distribution("fixed", value=12.5), 0, "x") == 12.5


def test_response_time_formula(envelope):
    model = parse_simulation(with_model(envelope(), profiles=[FIXED_PROFILE],
                                        agents=[{"agent_id": "a1", "profile": "fixed"}],
                                        tasks=[{"task_id": "task-1", "prompt_tokens": 500}])).latency_model
    sampler = Sampler(model, 0)
    # 30 ms + 20 ms per 1,000 prompt tokens x 500 + 100 tokens x 15 ms = 1,540 ms; no jitter.
    assert sampler.execution("task-1", "a1", "arithmetic") == (1540000, 100)
    assert sampler.covers("a1") and not sampler.covers("a2")


def test_draws_do_not_depend_on_order(envelope):
    profile = dict(FIXED_PROFILE, jitter_sigma=0.4, output_tokens={"default": {"kind": "exponential", "mean": 300}})
    model = parse_simulation(with_model(envelope(), profiles=[profile],
                                        agents=[{"agent_id": a, "profile": "fixed"} for a in ("a1", "a2")])).latency_model
    forward = [Sampler(model, 3).execution("task-1", a, "arithmetic") for a in ("a1", "a2")]
    backward = [Sampler(model, 3).execution("task-1", a, "arithmetic") for a in ("a2", "a1")][::-1]
    assert forward == backward and forward[0] != forward[1]
    assert Sampler(model, 4).execution("task-1", "a1", "arithmetic") != forward[0]


# -- input ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("change,path", [
    (lambda m: m["agents"].append({"agent_id": "a9", "profile": "fixed"}), "simulation.latency_model.agents[1].agent_id"),
    (lambda m: m["agents"].append({"agent_id": "a1", "profile": "fixed"}), "simulation.latency_model.agents"),
    (lambda m: m["agents"].__setitem__(0, {"agent_id": "a1", "profile": "gpu"}), "simulation.latency_model.agents[0].profile"),
    (lambda m: m["profiles"].append(dict(FIXED_PROFILE)), "simulation.latency_model.profiles"),
    (lambda m: m["profiles"][0].update(tpot_ms=-1), "simulation.latency_model.profiles[0].tpot_ms"),
    (lambda m: m["profiles"][0].update(jitter_sigma=True), "simulation.latency_model.profiles[0].jitter_sigma"),
    (lambda m: m["profiles"][0].update(output_tokens={}), "simulation.latency_model.profiles[0].output_tokens"),
    (lambda m: m["profiles"][0].update(output_tokens={"math": {"kind": "fixed", "value": 1}}),
     "simulation.latency_model.profiles[0].output_tokens"),                     # nothing covers arithmetic
    (lambda m: m["profiles"][0]["output_tokens"].update(default={"kind": "normal", "mean": 1}),
     "simulation.latency_model.profiles[0].output_tokens.default.kind"),
    (lambda m: m["profiles"][0]["output_tokens"].update(default={"kind": "exponential", "mean": 0}),
     "simulation.latency_model.profiles[0].output_tokens.default.mean"),
    (lambda m: m["profiles"][0]["output_tokens"].update(default={"kind": "mixture", "components": [
        {"weight": 1, "distribution": {"kind": "mixture", "components": []}}]}),
     "simulation.latency_model.profiles[0].output_tokens.default.components[0].distribution.kind"),
    (lambda m: m["profiles"][0]["output_tokens"].update(default={"kind": "mixture", "components": [
        {"weight": 0, "distribution": {"kind": "fixed", "value": 1}}]}),
     "simulation.latency_model.profiles[0].output_tokens.default.components[0].weight"),
    (lambda m: m.update(replications=0), "simulation.latency_model.replications"),
    (lambda m: m.update(replications=10001), "simulation.latency_model.replications"),
    (lambda m: m.update(seed=-1), "simulation.latency_model.seed"),
    (lambda m: m.update(tasks=[{"task_id": "task-1", "prompt_tokens": -1}]), "simulation.latency_model.tasks[0].prompt_tokens"),
    (lambda m: m.update(link_jitter_sigma=float("inf")), "simulation.latency_model.link_jitter_sigma"),
    (lambda m: m.update(extra=1), "simulation.latency_model"),
])
def test_latency_model_errors(envelope, change, path):
    model = {"profiles": [deepcopy(FIXED_PROFILE)], "agents": [{"agent_id": "a1", "profile": "fixed"}]}
    change(model)
    with pytest.raises(InputError) as error:
        parse_simulation(with_model(envelope(), **model))
    assert error.value.path == path


def test_executor_and_policy_must_be_a_pair(envelope):
    data = envelope("math_bft")
    data["planning"]["tasks"][0]["result_policy"] = "test-agreement-v1"
    for agent in data["planning"]["agents"]:
        agent["result_policies"].append("test-agreement-v1")
    with pytest.raises(InputError) as error:
        parse_simulation(data)
    assert error.value.path == "planning.tasks[0].result_policy"


def test_the_model_and_its_seed_are_part_of_the_identity(envelope):
    plain = parse_simulation(envelope())
    assert "latency_model" not in plain.normalized()["simulation"]          # identities without a model are unchanged
    base = dict(profiles=[FIXED_PROFILE], agents=[{"agent_id": "a1", "profile": "fixed"}])
    one = parse_simulation(with_model(envelope(), seed=1, **base)).simulation_id
    assert len({plain.simulation_id, one, parse_simulation(with_model(envelope(), seed=2, **base)).simulation_id}) == 3
    reordered = with_model(envelope(), seed=1, profiles=[FIXED_PROFILE, dict(FIXED_PROFILE, name="other")],
                           agents=[{"agent_id": "a2", "profile": "other"}, {"agent_id": "a1", "profile": "fixed"}])
    swapped = deepcopy(reordered)
    for key in ("profiles", "agents"):
        swapped["simulation"]["latency_model"][key].reverse()
    assert parse_simulation(reordered).simulation_id == parse_simulation(swapped).simulation_id


# -- runs ----------------------------------------------------------------------------------------

def test_sampled_overridden_and_quoted_durations(envelope):
    data = with_model(envelope(), profiles=[FIXED_PROFILE],
                      agents=[{"agent_id": a, "profile": "fixed"} for a in ("a1", "a2")])
    data["simulation"]["execution_ms"] = [{"task_id": "task-1", "agent_id": "a2", "duration_ms": 700}]
    m = members(run(data))
    assert (m["a1"]["duration_source"], m["a1"]["execution_us"], m["a1"]["output_tokens"]) == ("latency_model", 1530000, 100)
    assert (m["a2"]["duration_source"], m["a2"]["execution_us"]) == ("override", 700000)       # a script wins
    assert (m["a3"]["duration_source"], m["a3"]["execution_us"], m["a3"]["quoted_execution_ms"]) == ("quote", 500000, 500)
    # a1 is still working when the other three commit at 814 ms, so the cancellation stops it at 818 ms.
    assert (m["a1"]["state"], m["a1"]["worker_us"]) == ("STOPPED", 806000)


def test_link_jitter(envelope):
    profile = dict(FIXED_PROFILE, output_tokens={"default": {"kind": "fixed", "value": 0}}, ttft_ms=500, tpot_ms=0)
    base = dict(profiles=[profile], agents=[{"agent_id": "a1", "profile": "fixed"}])
    plain = run(envelope())
    still = run(with_model(envelope(), **base))
    jittered = run(with_model(envelope(), link_jitter_sigma=0.5, **base))
    starts = lambda result: [e["at_us"] for e in result.journal if e["event"] == "work_started"]
    assert starts(still) == starts(plain) == [12000] * 4         # 500 ms from the profile equals the quote
    assert starts(jittered) != starts(plain)
    assert jittered.replications["count"] == 1


def test_the_first_replication_is_the_detailed_run(envelope):
    quick = dict(FIXED_PROFILE, jitter_sigma=0.3, output_tokens={"default": {"kind": "fixed", "value": 20}})
    model = dict(seed=5, profiles=[quick],
                 agents=[{"agent_id": a, "profile": "fixed"} for a in ("a1", "a2", "a3", "a4")])
    single = run(with_model(envelope(), replications=1, **model))
    many = run(with_model(envelope(), replications=50, **model))
    assert single.journal == many.journal and single.tasks[0]["decided_at_us"] == many.tasks[0]["decided_at_us"]
    summary = many.replications
    assert summary["count"] == 50 and summary["seeds"] == [5, 54]
    assert sum(summary["tasks"][0]["states"].values()) == 50 and summary["tasks"][0]["correct_rate"] == 1.0
    assert run(with_model(envelope(), replications=50, **model)).replications == summary          # reproducible


def order_statistic_miss(p, n, needed):
    """Probability that fewer than `needed` of n independent members finish within the quote."""
    from math import comb
    return sum(comb(n, k) * (1 - p) ** k * p ** (n - k) for k in range(needed))


@pytest.mark.parametrize("name,n,needed", [("direct", 1, 1), ("cft_f1", 3, 2), ("bft_f1", 4, 3)])
def test_deadline_misses_follow_order_statistics(envelope, name, n, needed):
    """Each member's work exceeds its quote with probability about 0.1; with the deadline equal to
    the planner's estimate, a task misses only if fewer than the needed members finish in time."""
    quote = int(1000 * log(10)) + 1                         # p90 of an exponential with mean 1,000 ms
    data = deepcopy(envelope(name))
    data["planning"]["tasks"][0]["deadline_at"] = "2026-09-28T12:00:10Z"      # loose, to learn the estimate
    for q in data["planning"]["quotes"]:
        q["execution_ms"] = quote
    profile = {"name": "exp", "ttft_ms": 0, "tpot_ms": 1, "output_tokens": {"default": {"kind": "exponential", "mean": 1000}}}
    agents = [{"agent_id": a["agent_id"], "profile": "exp"} for a in data["planning"]["agents"]]
    estimate = run(data).tasks[0]["estimated_latency_ms"]
    data["planning"]["tasks"][0]["deadline_at"] = f"2026-09-28T12:00:{estimate // 1000:02d}.{estimate % 1000:03d}Z"
    summary = run(with_model(data, seed=11, replications=1000, profiles=[profile], agents=agents)).replications
    observed = summary["tasks"][0]["deadline_miss_rate"]
    predicted = order_statistic_miss(exp(-quote / 1000), n, needed)       # 0.100, 0.028, 0.052
    assert abs(observed - predicted) < 0.03, (observed, predicted)
    assert abs(summary["member_over_quote_rate"] - 0.1) < 0.03
