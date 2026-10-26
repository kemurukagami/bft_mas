"""Quotes from node profiles and prices (DECISIONS DEC-40)."""

from copy import deepcopy
import json
from math import log
from pathlib import Path

import pytest

from bft_mas.bootstrap import plan_snapshot
from bft_mas.domain import InputError
from bft_mas.interfaces.catalog import apply_catalog, load_catalog, parse_catalog
from bft_mas.interfaces.cli import main
from bft_mas.interfaces.scenario import parse_scenario
from bft_mas.interfaces.simulation import parse_simulation
from bft_mas.quoting import estimate, quote_values

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "examples" / "catalogs" / "published_nodes.json"
PRICED = ROOT / "examples" / "simulation" / "priced_batch.json"

FIXED = {"name": "fixed", "ttft_ms": 10, "prefill_ms_per_1k_tokens": 20, "tpot_ms": 5,
         "output_tokens": {"default": {"kind": "fixed", "value": 100}}}
# A check writes 10 tokens and a ranking 20, after a 100-token template (DEC-103's judgments, fixed for the tests).
JUDGMENTS = {"check": {"template_tokens": 100, "output_tokens": {"kind": "fixed", "value": 10}},
             "ranking": {"template_tokens": 100, "output_tokens": {"kind": "fixed", "value": 20}}}


def catalog(nodes=None, agents=None, **settings):
    data = {"catalog_schema_version": 1, "credit_usd": 0.000001,
            "nodes": nodes or [dict(FIXED, billing={"kind": "gpu_time", "usd_per_gpu_hour": 3.6, "gpus": 2, "share": 0.5})],
            "agents": agents or [{"agent_id": "a1", "node": "fixed"}], "judgments": JUDGMENTS}
    data.update(settings)
    return data


def test_the_example_catalog_parses():
    parsed = load_catalog(CATALOG)
    assert len(parsed.nodes) == 9 and parsed.credit_usd == 0.000001
    assert (parsed.time_percentile, parsed.cost_basis, parsed.samples) == (90, "mean", 20000)


@pytest.mark.parametrize("change,path", [
    (lambda c: c.update(catalog_schema_version=2), "catalog.catalog_schema_version"),
    (lambda c: c.update(extra=1), "catalog"),
    (lambda c: c.update(credit_usd=0), "catalog.credit_usd"),
    (lambda c: c.update(cost_basis="max"), "catalog.cost_basis"),
    (lambda c: c.update(time_percentile=101), "catalog.time_percentile"),
    (lambda c: c.update(samples=10), "catalog.samples"),
    (lambda c: c.update(nodes=[]), "catalog.nodes"),
    (lambda c: c["nodes"].append(deepcopy(c["nodes"][0])), "catalog.nodes"),
    (lambda c: c["nodes"][0].update(billing={"kind": "barter"}), "catalog.nodes[0].billing.kind"),
    (lambda c: c["nodes"][0]["billing"].update(share=1.5), "catalog.nodes[0].billing.share"),
    (lambda c: c["nodes"][0]["billing"].update(gpus=0), "catalog.nodes[0].billing.gpus"),
    (lambda c: c["nodes"][0].update(tpot_ms=-1), "catalog.nodes[0].tpot_ms"),
    (lambda c: c["agents"].append({"agent_id": "a2", "node": "missing"}), "catalog.agents[1].node"),
    (lambda c: c["agents"].append({"agent_id": "a1", "node": "fixed"}), "catalog.agents"),
    (lambda c: c.update(tasks=[{"task_id": "t", "prompt_tokens": -1}]), "catalog.tasks[0].prompt_tokens"),
])
def test_catalog_errors(change, path):
    data = catalog()
    change(data)
    with pytest.raises(InputError) as error:
        parse_catalog(data)
    assert error.value.path == path


def test_quote_values_follow_the_formulas():
    gpu = parse_catalog(catalog(samples=100))
    node = gpu.nodes[0]
    est = estimate(node, "math", 500, gpu)
    assert est.mean_ms == est.percentile_ms == 10 + 20 * 0.5 + 100 * 5           # 520 ms, no randomness
    # 2 GPUs x share 0.5 x 0.52 s x US$3.60 per hour = US$0.00052 = 520 microdollars.
    assert quote_values(node, est, 500, gpu) == (520, 520, pytest.approx(0.00052))
    tokens = parse_catalog(catalog(samples=100, nodes=[dict(FIXED, billing={
        "kind": "tokens", "usd_per_m_input": 1.0, "usd_per_m_output": 2.0})]))
    # 500 input tokens at US$1/M plus 100 output tokens at US$2/M = US$0.0007.
    assert quote_values(tokens.nodes[0], estimate(tokens.nodes[0], "math", 500, tokens), 500, tokens)[1] == 700


def test_percentiles_and_cost_basis():
    exp = dict(FIXED, ttft_ms=0, prefill_ms_per_1k_tokens=0, tpot_ms=1,
               output_tokens={"default": {"kind": "exponential", "mean": 1000}})
    mean_basis = parse_catalog(catalog(nodes=[dict(exp, billing={"kind": "gpu_time", "usd_per_gpu_hour": 3.6, "gpus": 1})]))
    est = estimate(mean_basis.nodes[0], "math", 0, mean_basis)
    assert abs(est.mean_tokens - 1000) < 30 and abs(est.percentile_ms - 1000 * log(10)) < 70     # p90 of an exponential
    pct_basis = parse_catalog(dict(catalog(nodes=[dict(exp, billing={"kind": "gpu_time", "usd_per_gpu_hour": 3.6, "gpus": 1})]),
                                   cost_basis="percentile"))
    assert quote_values(pct_basis.nodes[0], est, 0, pct_basis)[1] > quote_values(mean_basis.nodes[0], est, 0, mean_basis)[1]
    assert estimate(mean_basis.nodes[0], "math", 0, mean_basis) == est                    # deterministic


def test_regenerating_the_example_is_idempotent():
    document = json.loads(PRICED.read_text())
    regenerated, report = apply_catalog(document, load_catalog(CATALOG))
    assert regenerated == document
    assert report["quotes_written"] == 36 and len(report["estimates"]) == 18


def test_quotes_and_latency_model_agree(envelope):
    data = envelope("bft_f1")
    data["planning"]["tasks"][0]["budget"] = 10_000            # four members at 220 credits plus messages
    profile = dict(FIXED, output_tokens={"default": {"kind": "fixed", "value": 100}, "arithmetic": {"kind": "fixed", "value": 40}})
    cat = parse_catalog(catalog(nodes=[dict(profile, billing={"kind": "gpu_time", "usd_per_gpu_hour": 3.6, "gpus": 1})],
                                agents=[{"agent_id": a, "node": "fixed"} for a in ("a1", "a2", "a3", "a4")],
                                tasks=[{"task_id": "task-1", "prompt_tokens": 500}], samples=100))
    result, _ = apply_catalog(data, cat)
    quotes = result["planning"]["quotes"]
    # The sum workload's category is "arithmetic": 10 + 10 + 40 x 5 = 220 ms; 1 GPU x 0.22 s x US$3.60/h = 220 microdollars.
    assert {(q["execution_ms"], q["compute_cost"], q["version"]) for q in quotes} == {(220, 220, 2)}   # values changed: version 2
    # A ranking reads the template, the task and four outputs of 40 tokens (760 tokens) and writes 20:
    # 10 + 20 x 0.76 + 20 x 5 = 125.2 ms, quoted 126 ms and 126 credits.
    assert {(q["ranking_ms"], q["ranking_cost"]) for q in quotes} == {(126, 126)}
    sim = parse_simulation(result)
    assert dict(sim.latency_model.agents) == {a: "fixed" for a in ("a1", "a2", "a3", "a4")}
    assert dict(sim.latency_model.prompt_tokens) == {"task-1": 500}
    planning = plan_snapshot(sim.planning)
    assert planning.accepted and planning.solver.plan.selected[0].compute_cost == 4 * (220 + 126)


def test_planning_scenarios_need_categories_and_keep_other_quotes(scenario):
    data = scenario("feasible_capacity")
    node = dict(FIXED, billing={"kind": "tokens", "usd_per_m_input": 0, "usd_per_m_output": 1})
    with pytest.raises(InputError, match="give a category"):
        apply_catalog(data, parse_catalog(catalog(nodes=[node], samples=100)))      # pure-python-v1 has no category
    tasks = [{"task_id": t["task_id"], "category": "math"} for t in data["tasks"]]
    result, report = apply_catalog(data, parse_catalog(catalog(nodes=[node], tasks=tasks, samples=100)))
    snapshot = parse_scenario(result)
    assert {q.compute_cost for q in snapshot.quotes if q.agent_id == "a1"} == {100}        # 100 tokens at US$1/M
    others = [q for q in data["quotes"] if q["agent_id"] != "a1"]
    assert report["quotes_kept"] == len(others) and all(q in result["quotes"] for q in others)


@pytest.mark.parametrize("change,message", [
    (lambda c: c["agents"].append({"agent_id": "a99", "node": "fixed"}), "not an agent of the scenario"),
    (lambda c: c.update(tasks=[{"task_id": "nope", "category": "math"}]), "not a task of the scenario"),
    (lambda c: c["nodes"][0].update(output_tokens={"code": {"kind": "fixed", "value": 1}}), "no distribution for category"),
])
def test_references_are_checked_against_the_scenario(envelope, change, message):
    data = catalog(samples=100)
    change(data)
    with pytest.raises(InputError, match=message):
        apply_catalog(envelope("bft_f1"), parse_catalog(data))


def test_quote_command(tmp_path, capsys):
    output = tmp_path / "quoted.json"
    assert main(["quote", str(PRICED), str(CATALOG), "--output", str(output)]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["quote_status"] == "QUOTED" and printed["document"] is None
    assert json.loads(output.read_text()) == json.loads(PRICED.read_text())
    assert main(["quote", str(PRICED), str(CATALOG), "--output", str(PRICED)]) == 2          # never overwrite the input
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"catalog_schema_version": 1}))
    assert main(["quote", str(PRICED), str(bad)]) == 2
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["quote_status"] == "INVALID_INPUT"
