"""Strict decoding of the simulation envelope (archive/docs/MILESTONE_2_PLAN.md sections 1, 2, and 4).

The nested planning scenario is parsed by `parse_scenario` unchanged. Every simulation field is
enumerated; unknown fields, bad references, negative durations, and booleans in integer fields
are errors.
"""

from math import isfinite
from pathlib import Path

from bft_mas.domain import InputError, Mode
from bft_mas.interfaces.scenario import array, boolean, integer, mode, parse_scenario, read_json, record, string
from bft_mas.runtime import AGREEMENT_BACKEND, BACKENDS, PROTOCOLS_BACKEND, RANK_PBFT_BACKEND
from bft_mas.simulation.records import (
    CLAIMABLE, MESSAGE_TYPES, PROTOCOL_TYPES, Byzantine, Cancel, Crash, Distribution, ExecutionOverride, Inject,
    LatencyModel, LinkOverride, MessageFault, NodeProfile, Partition, ProposeAmendRateSettings, RankBroadcast, RankPbftSettings,
    RawResult, ResultOverride,
    Selector, Silent, SimulationInput,
)
from bft_mas.workloads import EXECUTORS, RESULT_POLICIES, digest

MAX_RAW_OUTPUT = 65536       # characters of a scripted raw output; the collectors' limits are 4 or 16 KiB
MAX_COPIES = 100
MAX_REPLICATIONS = 10_000
MAX_COMPONENTS = 16

FAULT_FIELDS = {
    "crash": ("agent_id", "at_ms"),
    "silent": ("task_id", "agent_id"),
    "result": ("task_id", "agent_id", "messages"),
    "inject": ("task_id", "agent_id", "at_ms", "output"),
    "delay": ("message", "extra_ms"),
    "drop": ("message",),
    "duplicate": ("message", "copies"),
    "partition": ("links", "start_ms", "end_ms"),
    "cancel": ("task_id", "at_ms"),
    "byzantine": ("task_id", "agent_id"),
}
BYZANTINE_FIELDS = ("output_to", "outputs", "favor", "omit", "equivocate", "silent_primary", "forge_prepare", "skip")
FAULT_OPTIONAL = {"inject": ("claimed",), "duplicate": ("after_ms",), "byzantine": BYZANTINE_FIELDS}
RANK_PBFT_FIELDS = ("ranking_ms", "output_wait_ms", "ranking_wait_ms", "view_timeout_ms")
PROPOSE_AMEND_RATE_FIELDS = ("check_ms", "ranking_ms", "leader_wait_ms", "ballot_wait_ms", "ranking_wait_ms",
                             "store_wait_ms")


def _reference(value, path, known, what):
    if string(value, path) not in known:
        raise InputError(path, f"unknown {what}")
    return value


def _raw_result(value, path, required=("output",)):
    record(value, path, required, ("claimed",))
    output = value["output"]
    if not isinstance(output, str) or len(output) > MAX_RAW_OUTPUT:
        raise InputError(path + ".output", f"expected a string of at most {MAX_RAW_OUTPUT} characters")
    claimed = value.get("claimed", {})
    if not isinstance(claimed, dict):
        raise InputError(path + ".claimed", "expected an object")
    unknown = set(claimed) - set(CLAIMABLE)
    if unknown:
        raise InputError(path + ".claimed", f"unknown fields: {', '.join(sorted(unknown))}")
    # Claimed values are untrusted content: any JSON value is kept as given for the collector to judge.
    return RawResult(output, tuple(sorted(claimed.items())))


def _selector(value, path, tasks, agents):
    record(value, path, ("type", "task_id"), ("agent_id", "occurrence", "to"))
    kind = string(value["type"], path + ".type")
    if kind not in MESSAGE_TYPES + PROTOCOL_TYPES:
        raise InputError(path + ".type", f"expected one of {', '.join(MESSAGE_TYPES + PROTOCOL_TYPES)}")
    to = None
    if "to" in value:
        if kind not in PROTOCOL_TYPES or kind == "reply":
            raise InputError(path + ".to", "only messages between members (protocol messages other than reply) have a receiving member")
        to = _reference(value["to"], path + ".to", agents, "agent")
    task_id = _reference(value["task_id"], path + ".task_id", tasks, "task")
    if kind == "decision":
        if "agent_id" in value:
            raise InputError(path + ".agent_id", "decision notices go from the collector to the orchestrator; omit agent_id")
        agent_id = None
    elif "agent_id" not in value:
        raise InputError(path, "missing fields: agent_id")
    else:
        agent_id = _reference(value["agent_id"], path + ".agent_id", agents, "agent")
    occurrence = integer(value["occurrence"], path + ".occurrence", 1) if "occurrence" in value else None
    return Selector(kind, task_id, agent_id, occurrence, to)


def _endpoint(value, path, tasks, agents):
    name = string(value, path)
    kind, _, ident = name.partition(":")
    if name == "orchestrator" or (kind == "agent" and ident in agents) or (kind in ("collector", "client") and ident in tasks):
        return name
    raise InputError(path, "expected orchestrator, agent:<agent_id>, collector:<task_id>, or client:<task_id> with a known identifier")


def _agents(value, path, agents, nonempty=True):
    ids = array(value, path)
    if nonempty and not ids:
        raise InputError(path, "must not be empty")
    result = tuple(_reference(a, f"{path}[{i}]", agents, "agent") for i, a in enumerate(ids))
    if len(set(result)) != len(result):
        raise InputError(path, "duplicate agents")
    return result


def _byzantine(value, path, fault_id, task_id, agent_id, agents):
    if not any(name in value for name in BYZANTINE_FIELDS):
        raise InputError(path, f"expected at least one of {', '.join(BYZANTINE_FIELDS)}")
    outputs = []
    for i, raw in enumerate(array(value.get("outputs", []), path + ".outputs")):
        at = f"{path}.outputs[{i}]"
        record(raw, at, ("to", "output"))
        output = raw["output"]
        if not isinstance(output, str) or len(output) > MAX_RAW_OUTPUT:
            raise InputError(at + ".output", f"expected a string of at most {MAX_RAW_OUTPUT} characters")
        outputs.append((_agents(raw["to"], at + ".to", agents), output))
    if "outputs" in value and "output_to" in value:
        raise InputError(path + ".outputs", "give either outputs or output_to")
    equivocate = value.get("equivocate", {"to": [], "omit": []})
    if "equivocate" in value:
        record(equivocate, path + ".equivocate", ("to", "omit"))
    skip = tuple(string(t, f"{path}.skip[{i}]") for i, t in enumerate(array(value.get("skip", []), path + ".skip")))
    unknown = sorted(set(skip) - set(PROTOCOL_TYPES))
    if unknown:
        raise InputError(path + ".skip", f"unknown protocol message types: {', '.join(unknown)}")
    return Byzantine(
        fault_id, task_id, agent_id,
        output_to=_agents(value["output_to"], path + ".output_to", agents, nonempty=False) if "output_to" in value else None,
        outputs=tuple(outputs),
        favor=_agents(value.get("favor", []), path + ".favor", agents, nonempty=False),
        omit=_agents(value.get("omit", []), path + ".omit", agents, nonempty=False),
        equivocate_to=_agents(equivocate["to"], path + ".equivocate.to", agents, nonempty="equivocate" in value),
        equivocate_omit=_agents(equivocate["omit"], path + ".equivocate.omit", agents, nonempty="equivocate" in value),
        silent_primary=boolean(value.get("silent_primary", False), path + ".silent_primary"),
        forge_prepare=boolean(value.get("forge_prepare", False), path + ".forge_prepare"),
        skip=tuple(sorted(set(skip))),
    )


def _fault(value, path, tasks, agents):
    if not isinstance(value, dict):
        raise InputError(path, "expected an object")
    kind = value.get("kind")
    if kind not in FAULT_FIELDS:
        raise InputError(path + ".kind", f"expected one of {', '.join(FAULT_FIELDS)}")
    record(value, path, ("id", "kind") + FAULT_FIELDS[kind], FAULT_OPTIONAL.get(kind, ()))
    fault_id = string(value["id"], path + ".id")
    task = lambda: _reference(value["task_id"], path + ".task_id", tasks, "task")
    agent = lambda: _reference(value["agent_id"], path + ".agent_id", agents, "agent")
    at = lambda: integer(value["at_ms"], path + ".at_ms")
    if kind == "crash":
        return Crash(fault_id, agent(), at())
    if kind == "silent":
        return Silent(fault_id, task(), agent())
    if kind == "result":
        messages = array(value["messages"], path + ".messages")
        if not messages:
            raise InputError(path + ".messages", "must not be empty")
        return ResultOverride(fault_id, task(), agent(),
                              tuple(_raw_result(m, f"{path}.messages[{i}]") for i, m in enumerate(messages)))
    if kind == "inject":
        message = _raw_result({k: value[k] for k in ("output", "claimed") if k in value}, path)
        return Inject(fault_id, task(), agent(), at(), message)
    if kind == "cancel":
        return Cancel(fault_id, task(), at())
    if kind == "byzantine":
        return _byzantine(value, path, fault_id, task(), agent(), agents)
    if kind == "partition":
        links = []
        for i, link in enumerate(array(value["links"], path + ".links")):
            at_link = f"{path}.links[{i}]"
            record(link, at_link, ("from", "to"))
            ends = (_endpoint(link["from"], at_link + ".from", tasks, agents),
                    _endpoint(link["to"], at_link + ".to", tasks, agents))
            if not any(end.startswith("agent:") for end in ends) or ends[0] == ends[1]:
                raise InputError(at_link, "a link joins a worker to another worker, the orchestrator, a collector, or a client")
            links.append(ends)
        if not links:
            raise InputError(path + ".links", "must not be empty")
        if len(set(links)) != len(links):
            raise InputError(path + ".links", "duplicate links")
        start, end = integer(value["start_ms"], path + ".start_ms"), integer(value["end_ms"], path + ".end_ms")
        if end <= start:
            raise InputError(path + ".end_ms", "must be after start_ms")
        return Partition(fault_id, tuple(sorted(links)), start, end)
    selector = _selector(value["message"], path + ".message", tasks, agents)
    if kind == "delay":
        return MessageFault(fault_id, kind, selector, extra_ms=integer(value["extra_ms"], path + ".extra_ms"))
    if kind == "drop":
        return MessageFault(fault_id, kind, selector)
    return MessageFault(fault_id, kind, selector, copies=integer(value["copies"], path + ".copies", 1, MAX_COPIES),
                        after_ms=integer(value.get("after_ms", 0), path + ".after_ms"))


def number(value, path, positive=False):
    """A finite, nonnegative (or positive) int or float, returned as a float; booleans are rejected."""
    if type(value) not in (int, float) or not isfinite(value) or value < 0 or (positive and value == 0):
        raise InputError(path, "expected a finite " + ("positive" if positive else "nonnegative") + " number")
    return float(value)


DISTRIBUTION_FIELDS = {"fixed": ("value",), "exponential": ("mean",), "lognormal": ("median", "sigma"),
                       "mixture": ("components",)}


def distribution(value, path, nested=False):
    kind = value.get("kind") if isinstance(value, dict) else None
    if kind not in DISTRIBUTION_FIELDS or (nested and kind == "mixture"):
        raise InputError(path + ".kind", "expected fixed, exponential, lognormal" + ("" if nested else ", or mixture"))
    record(value, path, ("kind",) + DISTRIBUTION_FIELDS[kind], ("max",))
    cap = number(value["max"], path + ".max", positive=True) if "max" in value else None
    if kind == "fixed":
        return Distribution(kind, value=number(value["value"], path + ".value"), max=cap)
    if kind == "exponential":
        return Distribution(kind, mean=number(value["mean"], path + ".mean", positive=True), max=cap)
    if kind == "lognormal":
        return Distribution(kind, median=number(value["median"], path + ".median", positive=True),
                            sigma=number(value["sigma"], path + ".sigma"), max=cap)
    components = []
    raw = array(value["components"], path + ".components")
    if not 1 <= len(raw) <= MAX_COMPONENTS:
        raise InputError(path + ".components", f"expected 1 to {MAX_COMPONENTS} components")
    for i, component in enumerate(raw):
        at = f"{path}.components[{i}]"
        record(component, at, ("weight", "distribution"))
        components.append((number(component["weight"], at + ".weight", positive=True),
                           distribution(component["distribution"], at + ".distribution", nested=True)))
    return Distribution(kind, components=tuple(components), max=cap)


PROFILE_FIELDS = (("name", "ttft_ms", "tpot_ms", "output_tokens"), ("prefill_ms_per_1k_tokens", "jitter_sigma"))


def node_profile(raw, at) -> NodeProfile:
    """One latency profile; the caller has checked the record's fields."""
    tokens = raw["output_tokens"]
    if not isinstance(tokens, dict) or not tokens:
        raise InputError(at + ".output_tokens", "expected a nonempty object mapping categories to distributions")
    return NodeProfile(
        string(raw["name"], at + ".name"), number(raw["ttft_ms"], at + ".ttft_ms"),
        number(raw.get("prefill_ms_per_1k_tokens", 0), at + ".prefill_ms_per_1k_tokens"),
        number(raw["tpot_ms"], at + ".tpot_ms"), number(raw.get("jitter_sigma", 0), at + ".jitter_sigma"),
        tuple(sorted((string(category, at + ".output_tokens"),
                      distribution(d, f"{at}.output_tokens.{category}")) for category, d in tokens.items())),
    )


def _latency_model(value, snapshot, path="simulation.latency_model") -> LatencyModel:
    record(value, path, ("profiles", "agents"), ("seed", "replications", "tasks", "link_jitter_sigma"))
    profiles = []
    for i, raw in enumerate(array(value["profiles"], path + ".profiles")):
        at = f"{path}.profiles[{i}]"
        record(raw, at, *PROFILE_FIELDS)
        profiles.append(node_profile(raw, at))
    if len({p.name for p in profiles}) != len(profiles):
        raise InputError(path + ".profiles", "duplicate profile names")
    by_name = {p.name: p for p in profiles}
    agent_ids = {a.agent_id for a in snapshot.agents}
    agents = []
    for i, raw in enumerate(array(value["agents"], path + ".agents")):
        at = f"{path}.agents[{i}]"
        record(raw, at, ("agent_id", "profile"))
        agents.append((_reference(raw["agent_id"], at + ".agent_id", agent_ids, "agent"),
                       _reference(raw["profile"], at + ".profile", by_name, "profile")))
    if len({a for a, _ in agents}) != len(agents):
        raise InputError(path + ".agents", "an agent has two profiles")
    tasks = {t.task_id: t for t in snapshot.tasks}
    prompts = []
    for i, raw in enumerate(array(value.get("tasks", []), path + ".tasks")):
        at = f"{path}.tasks[{i}]"
        record(raw, at, ("task_id", "prompt_tokens"))
        prompts.append((_reference(raw["task_id"], at + ".task_id", tasks, "task"),
                        integer(raw["prompt_tokens"], at + ".prompt_tokens", 0, 10**7)))
    if len({t for t, _ in prompts}) != len(prompts):
        raise InputError(path + ".tasks", "duplicate tasks")
    # Every agent with a profile needs an output-length distribution for each task it may serve.
    profile_of = dict(agents)
    for quote in snapshot.quotes:
        if quote.agent_id in profile_of:
            profile = by_name[profile_of[quote.agent_id]]
            category = EXECUTORS[tasks[quote.task_id].executor].category
            if category not in dict(profile.output_tokens) and "default" not in dict(profile.output_tokens):
                raise InputError(f"{path}.profiles[{profiles.index(profile)}].output_tokens",
                                 f"no distribution for category {category} or default (agent {quote.agent_id}, "
                                 f"task {quote.task_id})")
    return LatencyModel(
        integer(value.get("seed", 0), path + ".seed", 0, 2**63 - 1),
        integer(value.get("replications", 1), path + ".replications", 1, MAX_REPLICATIONS),
        tuple(sorted(profiles, key=lambda p: p.name)), tuple(sorted(agents)), tuple(sorted(prompts)),
        number(value.get("link_jitter_sigma", 0), path + ".link_jitter_sigma"),
    )


def check_inputs(data, snapshot, runner: str = "the simulator") -> dict:
    """`data["inputs"]` after checking that every task's workload and policy can be run and that
    its payload is valid and matches the task's input digest. `data["planning"]` is the raw
    scenario `snapshot` was parsed from, for error paths; `runner` names what runs the tasks."""
    inputs = data["inputs"]
    if not isinstance(inputs, dict):
        raise InputError("inputs", "expected an object")
    for ref in inputs:
        if not ref.startswith("artifact:") or not ref[len("artifact:"):].strip():
            raise InputError("inputs", f"keys must be artifact:<name> references: {ref}")
    index = {raw["task_id"]: i for i, raw in enumerate(data["planning"]["tasks"])}
    for task in snapshot.tasks:
        at = f"planning.tasks[{index[task.task_id]}]"
        executor = EXECUTORS.get(task.executor)
        if executor is None:
            raise InputError(at + ".executor", f"{runner} runs only {', '.join(sorted(EXECUTORS))}")
        if task.result_policy not in RESULT_POLICIES:
            raise InputError(at + ".result_policy", f"{runner} supports only {', '.join(sorted(RESULT_POLICIES))}")
        if task.result_policy not in executor.policies:
            raise InputError(at + ".result_policy", f"{executor.name} works with {', '.join(sorted(executor.policies))}")
        if task.input_ref not in inputs:
            raise InputError(at + ".input_ref", "must name an entry of inputs")
        payload = executor.check_input(inputs[task.input_ref], f"inputs.{task.input_ref}")
        if digest(payload) != task.input_digest:
            raise InputError(at + ".input_digest", "does not match the SHA-256 of the canonical input payload")
    unused = sorted(set(inputs) - {t.input_ref for t in snapshot.tasks})
    if unused:
        raise InputError("inputs", f"not referenced by any task: {', '.join(unused)}")
    return inputs


def byzantine_behavior(value, path, agent_id, agents) -> Byzantine:
    """A networked node's scripted lies, for tests: the fields of a `byzantine` fault without its
    id, task, and agent, applied to every BFT task the node serves."""
    if not isinstance(value, dict):
        raise InputError(path, "expected an object")
    record(value, path, (), BYZANTINE_FIELDS)
    return _byzantine(value, path, "behavior", "*", agent_id, agents)


def rank_broadcast(raw: dict, path: str) -> RankBroadcast | None:
    """The optional `broadcast` record of the `rank_pbft` settings (DECISIONS DEC-153): BFT committees then run
    `protocols/bft_rank_broadcast.py`. Shared with the networked runtime's batches."""
    if "broadcast" not in raw:
        return None
    fields = ("ranking_deadline_ms", "ranking_margin_ms")
    b = record(raw["broadcast"], f"{path}.broadcast", fields)
    deadline = integer(b["ranking_deadline_ms"], f"{path}.broadcast.ranking_deadline_ms", 1)
    margin = integer(b["ranking_margin_ms"], f"{path}.broadcast.ranking_margin_ms")
    if margin >= deadline:
        raise InputError(f"{path}.broadcast.ranking_margin_ms", "expected integer below ranking_deadline_ms")
    return RankBroadcast(deadline, margin)


def parse_simulation(data) -> SimulationInput:
    if isinstance(data, dict) and "simulation_schema_version" in data:
        if integer(data["simulation_schema_version"], "simulation_schema_version") != 1:
            raise InputError("simulation_schema_version", "only version 1 is supported")
    record(data, "$", ("simulation_schema_version", "planning", "inputs", "simulation"))
    try:
        snapshot = parse_scenario(data["planning"])
    except InputError as exc:
        raise InputError("planning" if exc.path == "$" else f"planning.{exc.path}", exc.message) from exc
    tasks = {t.task_id: t for t in snapshot.tasks}
    agents = {a.agent_id for a in snapshot.agents}
    inputs = check_inputs(data, snapshot)

    sim = record(data["simulation"], "simulation", (), ("planning_delay_ms", "stop_grace_ms", "agreement_backend",
                                                        "execution_ms", "link_latency_ms", "collector_ms", "faults",
                                                        "latency_model", "rank_pbft", "propose_amend_rate"))
    backend = string(sim.get("agreement_backend", AGREEMENT_BACKEND), "simulation.agreement_backend")
    if backend not in BACKENDS:
        raise InputError("simulation.agreement_backend", f"expected one of {', '.join(BACKENDS)}")
    rank_pbft = None
    if backend in (RANK_PBFT_BACKEND, PROTOCOLS_BACKEND):
        if "rank_pbft" not in sim:
            raise InputError("simulation", f"missing fields: rank_pbft (required by {backend})")
        raw = record(sim["rank_pbft"], "simulation.rank_pbft", RANK_PBFT_FIELDS, ("broadcast",))
        values = {name: integer(raw[name], f"simulation.rank_pbft.{name}") for name in RANK_PBFT_FIELDS}
        if values["view_timeout_ms"] < 1:
            raise InputError("simulation.rank_pbft.view_timeout_ms", "expected integer >= 1")
        rank_pbft = RankPbftSettings(**values, broadcast=rank_broadcast(raw, "simulation.rank_pbft"))
    elif "rank_pbft" in sim:
        raise InputError("simulation.rank_pbft",
                         f"only used with agreement_backend {RANK_PBFT_BACKEND} or {PROTOCOLS_BACKEND}")
    propose_amend_rate = None
    if backend == PROTOCOLS_BACKEND:
        if "propose_amend_rate" not in sim:
            raise InputError("simulation", f"missing fields: propose_amend_rate (required by {PROTOCOLS_BACKEND})")
        raw = record(sim["propose_amend_rate"], "simulation.propose_amend_rate", PROPOSE_AMEND_RATE_FIELDS)
        values = {name: integer(raw[name], f"simulation.propose_amend_rate.{name}")
                  for name in PROPOSE_AMEND_RATE_FIELDS}
        for name in ("leader_wait_ms", "ballot_wait_ms", "ranking_wait_ms", "store_wait_ms"):
            if values[name] < 1:
                raise InputError(f"simulation.propose_amend_rate.{name}", "expected integer >= 1")
        propose_amend_rate = ProposeAmendRateSettings(**values)
    elif "propose_amend_rate" in sim:
        raise InputError("simulation.propose_amend_rate", f"only used with agreement_backend {PROTOCOLS_BACKEND}")

    durations = []
    for i, raw in enumerate(array(sim.get("execution_ms", []), "simulation.execution_ms")):
        at = f"simulation.execution_ms[{i}]"
        record(raw, at, ("task_id", "agent_id", "duration_ms"))
        durations.append(ExecutionOverride(_reference(raw["task_id"], at + ".task_id", tasks, "task"),
                                           _reference(raw["agent_id"], at + ".agent_id", agents, "agent"),
                                           integer(raw["duration_ms"], at + ".duration_ms")))
    if len({(d.task_id, d.agent_id) for d in durations}) != len(durations):
        raise InputError("simulation.execution_ms", "duplicate task/agent pairs")

    regions = {r.name for r in snapshot.network.regions}
    latencies = []
    for i, raw in enumerate(array(sim.get("link_latency_ms", []), "simulation.link_latency_ms")):
        at = f"simulation.link_latency_ms[{i}]"
        record(raw, at, ("between", "latency_ms"))
        pair = array(raw["between"], at + ".between")
        if len(pair) != 2:
            raise InputError(at + ".between", "expected exactly two regions")
        a, b = sorted(_reference(name, at + ".between", regions, "region") for name in pair)
        latencies.append(LinkOverride(a, b, integer(raw["latency_ms"], at + ".latency_ms")))
    if len({(l.region_a, l.region_b) for l in latencies}) != len(latencies):
        raise InputError("simulation.link_latency_ms", "duplicate links")

    collector = sim.get("collector_ms", {})
    if not isinstance(collector, dict):
        raise InputError("simulation.collector_ms", "expected an object mapping modes to milliseconds")
    processing = tuple(sorted((mode(name, "simulation.collector_ms"), integer(ms, f"simulation.collector_ms.{name}"))
                              for name, ms in collector.items()))

    faults = [_fault(raw, f"simulation.faults[{i}]", tasks, agents)
              for i, raw in enumerate(array(sim.get("faults", []), "simulation.faults"))]
    if len({f.fault_id for f in faults}) != len(faults):
        raise InputError("simulation.faults", "duplicate fault ids")

    return SimulationInput(
        1, snapshot, tuple(sorted(inputs.items())),
        integer(sim.get("planning_delay_ms", 0), "simulation.planning_delay_ms"),
        integer(sim.get("stop_grace_ms", 0), "simulation.stop_grace_ms"), backend,
        tuple(sorted(durations, key=lambda d: (d.task_id, d.agent_id))),
        tuple(sorted(latencies, key=lambda l: (l.region_a, l.region_b))), processing,
        tuple(sorted(faults, key=lambda f: f.fault_id)),
        _latency_model(sim["latency_model"], snapshot) if "latency_model" in sim else None,
        rank_pbft,
        propose_amend_rate,
    )


def load_simulation(path: str | Path) -> SimulationInput:
    return parse_simulation(read_json(path))
