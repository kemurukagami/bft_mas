"""Strict JSON decoding into immutable, normalized static registry/task snapshots."""

from datetime import datetime, timezone
from math import isfinite
from pathlib import Path
import json
import re

from bft_mas.domain import (
    COST_MODELS, PROTOCOLS_AVERAGE, AgentSpec, Config, ExecutionQuote, InputError, Link, Location, Mode, Network,
    PlanningSnapshot, Region, TaskSpec,
)

JUDGMENTS = (("check_ms", "check_cost"), ("ranking_ms", "ranking_cost"))
from bft_mas.estimators.geography import nearest_region


def record(value, path, required, optional=()):
    if not isinstance(value, dict):
        raise InputError(path, "expected an object")
    missing = set(required) - value.keys()
    unknown = value.keys() - set(required) - set(optional)
    if missing:
        raise InputError(path, f"missing fields: {', '.join(sorted(missing))}")
    if unknown:
        raise InputError(path, f"unknown fields: {', '.join(sorted(unknown))}")
    return value


def integer(value, path, minimum=0, maximum=None):
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        raise InputError(path, f"expected integer >= {minimum}" + (f" and <= {maximum}" if maximum is not None else ""))
    return value


def string(value, path):
    if not isinstance(value, str) or not value.strip():
        raise InputError(path, "expected nonempty string")
    return value


def boolean(value, path):
    if type(value) is not bool:
        raise InputError(path, "expected boolean")
    return value


def array(value, path):
    if not isinstance(value, list):
        raise InputError(path, "expected array")
    return value


def strings(value, path, nonempty=False):
    values = [string(v, f"{path}[{i}]") for i, v in enumerate(array(value, path))]
    if len(set(values)) != len(values):
        raise InputError(path, "duplicate entries")
    if nonempty and not values:
        raise InputError(path, "must not be empty")
    return frozenset(values)


def timestamp(value, path):
    try:
        parsed = datetime.fromisoformat(string(value, path).replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("timezone required")
        return parsed.astimezone(timezone.utc)
    except (ValueError, OverflowError) as exc:
        raise InputError(path, "expected timezone-aware ISO 8601 timestamp") from exc


def mode(value, path):
    try:
        return Mode(string(value, path))
    except ValueError as exc:
        raise InputError(path, "expected direct, cft, or bft") from exc


def modes(value, path):
    return frozenset(mode(v, path) for v in strings(value, path, nonempty=True))


def unique(records, key, path):
    values = [key(v) for v in records]
    if len(values) != len(set(values)):
        raise InputError(path, "duplicate identifiers or pairs")


def location(value, path):
    record(value, path, ("latitude", "longitude"))
    coordinates = []
    for name, limit in (("latitude", 90), ("longitude", 180)):
        number = value[name]
        if (type(number) not in (int, float) or not -limit <= number <= limit
                or not isfinite(number)):
            raise InputError(f"{path}.{name}", f"expected finite number between {-limit} and {limit} degrees")
        coordinates.append(float(number) if number else 0.0)
    return Location(*coordinates)


def network(value, path="network"):
    """Region centers, the orchestrator's location, and one link per unordered region pair."""
    record(value, path, ("regions", "orchestrator_location", "links"))
    regions = []
    for i, raw in enumerate(array(value["regions"], path + ".regions")):
        at = f"{path}.regions[{i}]"
        record(raw, at, ("name", "location"))
        regions.append(Region(string(raw["name"], at + ".name"), location(raw["location"], at + ".location")))
    if not regions:
        raise InputError(path + ".regions", "must not be empty")
    unique(regions, lambda r: r.name, path + ".regions")
    if len({r.location for r in regions}) != len(regions):
        raise InputError(path + ".regions", "two regions share a center")
    regions = tuple(sorted(regions, key=lambda r: r.name))
    names = [r.name for r in regions]
    links = {}
    for i, raw in enumerate(array(value["links"], path + ".links")):
        at = f"{path}.links[{i}]"
        record(raw, at, ("between", "message_price", "latency_ms"))
        pair = array(raw["between"], at + ".between")
        if len(pair) != 2:
            raise InputError(at + ".between", "expected exactly two regions")
        for name in pair:
            if string(name, at + ".between") not in names:
                raise InputError(at + ".between", "unknown region")
        a, b = sorted(pair)
        if (a, b) in links:
            raise InputError(path + ".links", f"duplicate link: {a}-{b}")
        links[a, b] = Link(a, b, integer(raw["message_price"], at + ".message_price"),
                           integer(raw["latency_ms"], at + ".latency_ms"))
    missing = [f"{a}-{b}" for i, a in enumerate(names) for b in names[i:] if (a, b) not in links]
    if missing:
        raise InputError(path + ".links", f"missing links: {', '.join(missing)}")
    # The BFT cost bound and the latency estimate rely on the triangle inequality.
    for field in ("message_price", "latency_ms"):
        table = {(a, b): getattr(links[min(a, b), max(a, b)], field) for a in names for b in names}
        for a in names:
            for b in names:
                for via in names:
                    if table[a, b] > table[a, via] + table[via, b]:
                        raise InputError(path + ".links", f"{field} violates the triangle inequality: "
                                                          f"{a}-{b} exceeds {a}-{via} plus {via}-{b}")
    orchestrator = location(value["orchestrator_location"], path + ".orchestrator_location")
    return Network(regions, orchestrator, nearest_region(orchestrator, regions),
                   tuple(links[key] for key in sorted(links)))


def agreement_table(value, path):
    """Non-network agreement processing time per mode and fault tolerance."""
    record(value, path, (), [m.value for m in Mode])
    table = []
    for name, by_f in value.items():
        at = f"{path}.{name}"
        if not isinstance(by_f, dict) or not by_f:
            raise InputError(at, "expected a nonempty object mapping fault tolerance to milliseconds")
        entries = []
        for key, ms in by_f.items():
            if not isinstance(key, str) or not re.fullmatch(r"0|[1-9][0-9]*", key):
                raise InputError(at, f"invalid fault tolerance key: {key}")
            if name == Mode.DIRECT.value and key != "0":
                raise InputError(at, "direct mode only supports fault tolerance 0")
            entries.append((int(key), integer(ms, f"{at}.{key}")))
        table.append((Mode(name), tuple(sorted(entries))))
    return tuple(sorted(table))


def parse_scenario(data) -> PlanningSnapshot:
    if isinstance(data, dict) and "schema_version" in data:
        if integer(data["schema_version"], "schema_version") != 4:
            raise InputError("schema_version", "only version 4 is supported; earlier versions are not migrated")
    record(data, "$", ("schema_version", "planning_time", "skills", "network", "agents", "tasks", "quotes", "config"))
    now = timestamp(data["planning_time"], "planning_time")
    skills = strings(data["skills"], "skills")
    net = network(data["network"])
    c = record(data["config"], "config", ("credit_unit", "setup_ms", "agreement_ms", "bound_provenance"),
               ("heartbeat_max_age_ms", "generation_limit", "solver_time_limit_ms", "seed", "accept_feasible", "search",
                "cost_model", "amendment_permille", "leader_change_permille"))
    provenance = string(c["bound_provenance"], "config.bound_provenance")
    if provenance not in {"assumed", "measured", "guaranteed"}:
        raise InputError("config.bound_provenance", "expected assumed, measured, or guaranteed")
    search = c.get("search", "auto")
    if search not in ("auto", "exact", "bounded"):
        raise InputError("config.search", "expected auto, exact, or bounded")
    cost_model = c.get("cost_model", COST_MODELS[0])
    if cost_model not in COST_MODELS:
        raise InputError("config.cost_model", f"expected {', '.join(COST_MODELS)}")
    rates = {}
    for name in ("amendment_permille", "leader_change_permille"):
        rates[name] = integer(c.get(name, 0), f"config.{name}", 0, 1000)
        if rates[name] and cost_model != PROTOCOLS_AVERAGE:
            raise InputError(f"config.{name}", f"only used with cost_model {PROTOCOLS_AVERAGE}")
    config = Config(
        string(c["credit_unit"], "config.credit_unit"), integer(c["setup_ms"], "config.setup_ms"),
        agreement_table(c["agreement_ms"], "config.agreement_ms"), provenance,
        integer(c.get("heartbeat_max_age_ms", 60000), "config.heartbeat_max_age_ms"),
        integer(c.get("generation_limit", 100000), "config.generation_limit", 1),
        integer(c.get("solver_time_limit_ms", 30000), "config.solver_time_limit_ms"),
        integer(c.get("seed", 0), "config.seed", 0, 2147483647),
        boolean(c.get("accept_feasible", False), "config.accept_feasible"), search, cost_model,
        rates["amendment_permille"], rates["leader_change_permille"],
    )
    agreement = {m: dict(by_f) for m, by_f in config.agreement_ms}
    agents = []
    for i, a in enumerate(array(data["agents"], "agents")):
        path = f"agents[{i}]"
        record(a, path, ("agent_id", "version", "skills", "capacity_slots", "available_slots", "modes", "executors", "result_policies", "location", "public_identity", "available", "last_heartbeat"))
        capacity = integer(a["capacity_slots"], path + ".capacity_slots", maximum=10**9)
        where = location(a["location"], path + ".location")
        agent = AgentSpec(
            string(a["agent_id"], path + ".agent_id"), integer(a["version"], path + ".version", 1),
            strings(a["skills"], path + ".skills"), capacity,
            integer(a["available_slots"], path + ".available_slots", maximum=capacity),
            modes(a["modes"], path + ".modes"), strings(a["executors"], path + ".executors", True),
            strings(a["result_policies"], path + ".result_policies", True),
            where, nearest_region(where, net.regions), string(a["public_identity"], path + ".public_identity"),
            boolean(a["available"], path + ".available"), timestamp(a["last_heartbeat"], path + ".last_heartbeat"),
        )
        if not agent.skills <= skills:
            raise InputError(path + ".skills", "unknown skill identifiers")
        if agent.last_heartbeat > now:
            raise InputError(path + ".last_heartbeat", "heartbeat is after planning time")
        agents.append(agent)
    unique(agents, lambda a: a.agent_id, "agents")
    unique(agents, lambda a: a.public_identity, "agents.public_identity")
    tasks = []
    for i, t in enumerate(array(data["tasks"], "tasks")):
        path = f"tasks[{i}]"
        record(t, path, ("task_id", "version", "required_skills", "input_ref", "input_digest", "budget", "deadline_at", "allowed_modes", "fault_tolerance", "executor", "result_policy", "client_location"))
        client = location(t["client_location"], path + ".client_location")
        task = TaskSpec(
            string(t["task_id"], path + ".task_id"), integer(t["version"], path + ".version", 1),
            strings(t["required_skills"], path + ".required_skills"), string(t["input_ref"], path + ".input_ref"),
            string(t["input_digest"], path + ".input_digest"), integer(t["budget"], path + ".budget"),
            timestamp(t["deadline_at"], path + ".deadline_at"), modes(t["allowed_modes"], path + ".allowed_modes"),
            integer(t["fault_tolerance"], path + ".fault_tolerance"), string(t["executor"], path + ".executor"),
            string(t["result_policy"], path + ".result_policy"), client, nearest_region(client, net.regions),
        )
        if not re.fullmatch(r"[0-9a-f]{64}", task.input_digest):
            raise InputError(path + ".input_digest", "expected lowercase SHA-256 hex digest")
        if not task.required_skills <= skills:
            raise InputError(path + ".required_skills", "unknown skill identifiers")
        if task.deadline_at <= now:
            raise InputError(path + ".deadline_at", "deadline must be after planning time")
        if task.fault_tolerance and Mode.DIRECT in task.allowed_modes:
            raise InputError(path + ".allowed_modes", "direct mode is incompatible with positive fault tolerance")
        for allowed in sorted(task.allowed_modes):
            if task.fault_tolerance not in agreement.get(allowed, {}):
                raise InputError(path + ".allowed_modes", f"config.agreement_ms has no entry for mode {allowed} "
                                                          f"at fault tolerance {task.fault_tolerance}")
        tasks.append(task)
    if not tasks:
        raise InputError("tasks", "batch must not be empty")
    unique(tasks, lambda t: t.task_id, "tasks")
    agent_ids = {a.agent_id for a in agents}
    task_ids = {t.task_id for t in tasks}
    needs = {}                                   # the judgments a task's committees use under the average model
    for t in tasks:
        needs[t.task_id] = []
        if cost_model == PROTOCOLS_AVERAGE:
            if Mode.CFT in t.allowed_modes and t.fault_tolerance:
                needs[t.task_id].append(JUDGMENTS[0])
            if Mode.BFT in t.allowed_modes or (Mode.CFT in t.allowed_modes and t.fault_tolerance
                                               and rates["amendment_permille"]):
                needs[t.task_id].append(JUDGMENTS[1])
    quotes = []
    for i, quote in enumerate(array(data["quotes"], "quotes")):
        path = f"quotes[{i}]"
        record(quote, path, ("task_id", "agent_id", "version", "compute_cost", "execution_ms", "expires_at"),
               tuple(name for pair in JUDGMENTS for name in pair))
        for pair in JUDGMENTS:                   # a judgment's time and price come together
            if (pair[0] in quote) != (pair[1] in quote):
                raise InputError(path, f"{pair[0]} and {pair[1]} go together")
        judged = {name: integer(quote[name], f"{path}.{name}") if name in quote else None
                  for pair in JUDGMENTS for name in pair}
        raw = quote
        quote = ExecutionQuote(
            string(raw["task_id"], path + ".task_id"), string(raw["agent_id"], path + ".agent_id"),
            integer(raw["version"], path + ".version", 1), integer(raw["compute_cost"], path + ".compute_cost"),
            integer(raw["execution_ms"], path + ".execution_ms"), timestamp(raw["expires_at"], path + ".expires_at"),
            **judged,
        )
        if quote.task_id not in task_ids or quote.agent_id not in agent_ids:
            raise InputError(path, "unknown task or agent reference")
        if needs[quote.task_id]:                 # the judgments a committee's average path uses (DEC-103)
            missing = [name for pair in needs[quote.task_id] for name in pair if name not in raw]
            if missing:
                raise InputError(path, f"missing fields: {', '.join(missing)} (cost_model {PROTOCOLS_AVERAGE} prices "
                                       f"the checks and rankings of task {quote.task_id}'s committees)")
        quotes.append(quote)
    unique(quotes, lambda v: (v.task_id, v.agent_id), "quotes")
    return PlanningSnapshot(
        4, now, skills, tuple(sorted(agents, key=lambda a: a.agent_id)),
        tuple(sorted(tasks, key=lambda t: t.task_id)), tuple(sorted(quotes, key=lambda v: (v.task_id, v.agent_id))),
        net, config,
    )


def read_json(path: str | Path):
    """Decode a JSON file, rejecting duplicate keys and NaN/Infinity."""
    def object_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise InputError("$", f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def invalid_constant(value):
        raise InputError("$", f"invalid JSON constant: {value}")

    try:
        return json.loads(Path(path).read_text(), object_pairs_hook=object_pairs, parse_constant=invalid_constant)
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise InputError("$", f"invalid JSON: {exc}") from exc


def load_scenario(path: str | Path) -> PlanningSnapshot:
    return parse_scenario(read_json(path))
