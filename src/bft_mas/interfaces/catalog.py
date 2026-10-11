"""Strict decoding of a node catalog, and writing the quotes it implies into a planning scenario
or a simulation envelope (`bft-mas quote`; DECISIONS DEC-40).

A catalog lists nodes (a latency profile plus how the node is billed), assigns agents of the
scenario to nodes, and gives each task's workload category and prompt length. Every quote of a
catalogued agent is regenerated; quotes of other agents are kept. For an envelope, the
simulator's latency model is set to the same profiles, so planning and simulation agree.
"""

from copy import deepcopy
from datetime import timedelta
from pathlib import Path

from bft_mas.domain import InputError, to_data
from bft_mas.interfaces.scenario import array, integer, parse_scenario, read_json, record, string, timestamp
from bft_mas.interfaces.simulation import PROFILE_FIELDS, node_profile, number, parse_simulation
from bft_mas.quoting import Catalog, GpuBilling, Node, TokenBilling, estimate, quote_values
from bft_mas.simulation.records import Distribution, NodeProfile
from bft_mas.workloads import EXECUTORS

MAX_SAMPLES = 200_000


def _billing(value, path):
    kind = value.get("kind") if isinstance(value, dict) else None
    if kind == "gpu_time":
        record(value, path, ("kind", "usd_per_gpu_hour", "gpus"), ("share", "source"))
        share = number(value.get("share", 1), path + ".share", positive=True)
        if share > 1:
            raise InputError(path + ".share", "must be at most 1 (the whole node)")
        return GpuBilling(number(value["usd_per_gpu_hour"], path + ".usd_per_gpu_hour"),
                          integer(value["gpus"], path + ".gpus", 1), share)
    if kind == "tokens":
        record(value, path, ("kind", "usd_per_m_input", "usd_per_m_output"), ("source",))
        return TokenBilling(number(value["usd_per_m_input"], path + ".usd_per_m_input"),
                            number(value["usd_per_m_output"], path + ".usd_per_m_output"))
    raise InputError(path + ".kind", "expected gpu_time or tokens")


def parse_catalog(data) -> Catalog:
    root = "catalog"
    if isinstance(data, dict) and "catalog_schema_version" in data:
        if integer(data["catalog_schema_version"], root + ".catalog_schema_version") != 1:
            raise InputError(root + ".catalog_schema_version", "only version 1 is supported")
    record(data, root, ("catalog_schema_version", "credit_usd", "nodes", "agents"),
           ("time_percentile", "cost_basis", "quote_validity_s", "samples", "seed", "tasks", "default_prompt_tokens",
            "notes"))
    if "notes" in data:
        for i, note in enumerate(array(data["notes"], root + ".notes")):
            string(note, f"{root}.notes[{i}]")
    basis = data.get("cost_basis", "mean")
    if basis not in ("mean", "percentile"):
        raise InputError(root + ".cost_basis", "expected mean or percentile")
    nodes = []
    for i, raw in enumerate(array(data["nodes"], root + ".nodes")):
        at = f"{root}.nodes[{i}]"
        record(raw, at, PROFILE_FIELDS[0] + ("billing",), PROFILE_FIELDS[1] + ("source",))
        nodes.append(Node(node_profile(raw, at), _billing(raw["billing"], at + ".billing")))
    if not nodes:
        raise InputError(root + ".nodes", "must not be empty")
    names = {n.profile.name for n in nodes}
    if len(names) != len(nodes):
        raise InputError(root + ".nodes", "duplicate node names")
    agents = []
    for i, raw in enumerate(array(data["agents"], root + ".agents")):
        at = f"{root}.agents[{i}]"
        record(raw, at, ("agent_id", "node"))
        if string(raw["node"], at + ".node") not in names:
            raise InputError(at + ".node", "unknown node")
        agents.append((string(raw["agent_id"], at + ".agent_id"), raw["node"]))
    if len({a for a, _ in agents}) != len(agents):
        raise InputError(root + ".agents", "an agent is assigned to two nodes")
    tasks = []
    for i, raw in enumerate(array(data.get("tasks", []), root + ".tasks")):
        at = f"{root}.tasks[{i}]"
        record(raw, at, ("task_id",), ("category", "prompt_tokens"))
        tasks.append((string(raw["task_id"], at + ".task_id"),
                      string(raw["category"], at + ".category") if "category" in raw else None,
                      integer(raw["prompt_tokens"], at + ".prompt_tokens", 0, 10**7) if "prompt_tokens" in raw else None))
    if len({t for t, _, _ in tasks}) != len(tasks):
        raise InputError(root + ".tasks", "duplicate tasks")
    return Catalog(
        number(data["credit_usd"], root + ".credit_usd", positive=True),
        integer(data.get("time_percentile", 90), root + ".time_percentile", 1, 100), basis,
        integer(data.get("quote_validity_s", 3600), root + ".quote_validity_s", 1),
        integer(data.get("samples", 20000), root + ".samples", 100, MAX_SAMPLES),
        integer(data.get("seed", 0), root + ".seed", 0, 2**63 - 1),
        tuple(nodes), tuple(sorted(agents)), tuple(sorted(tasks, key=lambda t: t[0])),
        integer(data.get("default_prompt_tokens", 0), root + ".default_prompt_tokens", 0, 10**7),
    )


def load_catalog(path: str | Path) -> Catalog:
    return parse_catalog(read_json(path))


def distribution_json(d: Distribution) -> dict:
    out = {"kind": d.kind}
    if d.kind == "fixed":
        out["value"] = d.value
    elif d.kind == "exponential":
        out["mean"] = d.mean
    elif d.kind == "lognormal":
        out.update(median=d.median, sigma=d.sigma)
    else:
        out["components"] = [{"weight": w, "distribution": distribution_json(c)} for w, c in d.components]
    if d.max is not None:
        out["max"] = d.max
    return out


def profile_json(p: NodeProfile) -> dict:
    return {"name": p.name, "ttft_ms": p.ttft_ms, "prefill_ms_per_1k_tokens": p.prefill_ms_per_1k_tokens,
            "tpot_ms": p.tpot_ms, "jitter_sigma": p.jitter_sigma,
            "output_tokens": {category: distribution_json(d) for category, d in p.output_tokens}}


def apply_catalog(document, catalog: Catalog) -> tuple[dict, dict]:
    """The document with regenerated quotes (and, for an envelope, the matching latency model),
    and a report of the estimates behind them."""
    envelope = isinstance(document, dict) and "simulation_schema_version" in document
    snapshot = parse_simulation(document).planning if envelope else parse_scenario(document)
    tasks = {t.task_id: t for t in snapshot.tasks}
    agents = {a.agent_id for a in snapshot.agents}
    nodes = {n.profile.name: n for n in catalog.nodes}
    for i, (agent_id, _) in enumerate(catalog.agents):
        if agent_id not in agents:
            raise InputError(f"catalog.agents[{i}].agent_id", f"{agent_id} is not an agent of the scenario")
    listed = {}
    for i, (task_id, category, prompt) in enumerate(catalog.tasks):
        if task_id not in tasks:
            raise InputError(f"catalog.tasks[{i}].task_id", f"{task_id} is not a task of the scenario")
        listed[task_id] = (category, prompt)
    settings = {}
    for task_id, task in tasks.items():
        category, prompt = listed.get(task_id, (None, None))
        if category is None:
            if task.executor not in EXECUTORS:
                raise InputError("catalog.tasks", f"give a category for {task_id}: its executor {task.executor} has none")
            category = EXECUTORS[task.executor].category
        settings[task_id] = (category, catalog.default_prompt_tokens if prompt is None else prompt)
    for i, node in enumerate(catalog.nodes):
        covered = dict(node.profile.output_tokens)
        for agent_id, name in catalog.agents:
            if name != node.profile.name:
                continue
            for task_id, (category, _) in sorted(settings.items()):
                if category not in covered and "default" not in covered:
                    raise InputError(f"catalog.nodes[{i}].output_tokens",
                                     f"no distribution for category {category} or default (agent {agent_id}, task {task_id})")

    planning = document["planning"] if envelope else document
    existing = {(q["task_id"], q["agent_id"]): q for q in planning["quotes"]}
    quoted_agents = {agent_id for agent_id, _ in catalog.agents}
    kept = [q for q in planning["quotes"] if q["agent_id"] not in quoted_agents]
    expires = snapshot.planning_time + timedelta(seconds=catalog.quote_validity_s)
    cache, quotes = {}, []
    for task_id in sorted(tasks):
        category, prompt = settings[task_id]
        for agent_id, name in catalog.agents:
            key = (name, category, prompt)
            if key not in cache:
                est = estimate(nodes[name], category, prompt, catalog)
                cache[key] = (est, quote_values(nodes[name], est, prompt, catalog))
            _, (execution_ms, credits, _) = cache[key]
            quote = {"task_id": task_id, "agent_id": agent_id, "version": 1, "compute_cost": credits,
                     "execution_ms": execution_ms, "expires_at": to_data(expires)}
            old = existing.get((task_id, agent_id))
            if old is not None:      # keep the version when nothing changed, so regenerating is idempotent
                same = (old["compute_cost"], old["execution_ms"], timestamp(old["expires_at"], "quote")) == (
                    credits, execution_ms, expires)
                quote["version"] = old["version"] if same else old["version"] + 1
            quotes.append(quote)

    result = deepcopy(document)
    target = result["planning"] if envelope else result
    target["quotes"] = sorted(kept + quotes, key=lambda q: (q["task_id"], q["agent_id"]))
    if envelope:
        model = result["simulation"].get("latency_model", {})
        model.update(profiles=[profile_json(n.profile) for n in catalog.nodes],
                     agents=[{"agent_id": a, "profile": n} for a, n in catalog.agents],
                     tasks=[{"task_id": t, "prompt_tokens": settings[t][1]} for t in sorted(settings)])
        result["simulation"]["latency_model"] = model
        parse_simulation(result)          # the result must be valid input
    else:
        parse_scenario(result)
    report = {
        "credit_usd": catalog.credit_usd, "time_percentile": catalog.time_percentile, "cost_basis": catalog.cost_basis,
        "quotes_written": len(quotes), "quotes_kept": len(kept),
        "estimates": [{
            "node": name, "category": category, "prompt_tokens": prompt,
            "mean_output_tokens": round(est.mean_tokens, 1), "mean_s": round(est.mean_ms / 1000, 3),
            f"p{catalog.time_percentile}_s": round(est.percentile_ms / 1000, 3),
            "execution_ms": execution_ms, "price_usd": round(usd, 6), "compute_cost": credits,
        } for (name, category, prompt), (est, (execution_ms, credits, usd)) in sorted(cache.items())],
    }
    return result, report
