"""Strict JSON decoding into immutable, normalized static registry/task snapshots."""

from datetime import datetime, timezone
from math import gcd, isfinite
from pathlib import Path
import json
import re

from bft_mas.domain import (
    AgentSpec, Config, ExecutionQuote, InputError, Location, Mode,
    PlanningSnapshot, TaskSpec,
)
from bft_mas.estimators.geography import pairwise_distances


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


def mode_prices(value, path, all_modes=False):
    record(value, path, [m.value for m in Mode] if all_modes else (), [m.value for m in Mode])
    return tuple(sorted((mode(k, path), integer(v, f"{path}.{k}")) for k, v in value.items()))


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


def parse_scenario(data) -> PlanningSnapshot:
    if isinstance(data, dict) and "schema_version" in data:
        if integer(data["schema_version"], "schema_version") != 2:
            raise InputError("schema_version", "only version 2 is supported; use coordinate locations and remove input distances")
    record(data, "$", ("schema_version", "planning_time", "skills", "agents", "tasks", "quotes", "config"))
    now = timestamp(data["planning_time"], "planning_time")
    skills = strings(data["skills"], "skills")
    c = record(data["config"], "config", ("credit_unit", "distance_unit", "lambda", "setup_ms", "agreement_ms", "bound_provenance"),
               ("heartbeat_max_age_ms", "generation_limit", "solver_time_limit_ms", "seed", "accept_feasible"))
    weight = record(c["lambda"], "config.lambda", ("numerator", "denominator"))
    p = integer(weight["numerator"], "config.lambda.numerator")
    q = integer(weight["denominator"], "config.lambda.denominator", 1)
    divisor = gcd(p, q)
    provenance = string(c["bound_provenance"], "config.bound_provenance")
    if provenance not in {"assumed", "measured", "guaranteed"}:
        raise InputError("config.bound_provenance", "expected assumed, measured, or guaranteed")
    if c["distance_unit"] != "meter":
        raise InputError("config.distance_unit", "expected meter for geographic distances")
    config = Config(
        string(c["credit_unit"], "config.credit_unit"), string(c["distance_unit"], "config.distance_unit"), p // divisor, q // divisor,
        integer(c["setup_ms"], "config.setup_ms"), mode_prices(c["agreement_ms"], "config.agreement_ms", True), provenance,
        integer(c.get("heartbeat_max_age_ms", 60000), "config.heartbeat_max_age_ms"),
        integer(c.get("generation_limit", 100000), "config.generation_limit", 1),
        integer(c.get("solver_time_limit_ms", 30000), "config.solver_time_limit_ms"),
        integer(c.get("seed", 0), "config.seed", 0, 2147483647),
        boolean(c.get("accept_feasible", False), "config.accept_feasible"),
    )
    agents = []
    for i, a in enumerate(array(data["agents"], "agents")):
        path = f"agents[{i}]"
        record(a, path, ("agent_id", "version", "skills", "capacity_slots", "available_slots", "modes", "executors", "result_policies", "location", "public_identity", "available", "last_heartbeat"))
        capacity = integer(a["capacity_slots"], path + ".capacity_slots", maximum=10**9)
        agent = AgentSpec(
            string(a["agent_id"], path + ".agent_id"), integer(a["version"], path + ".version", 1),
            strings(a["skills"], path + ".skills"), capacity,
            integer(a["available_slots"], path + ".available_slots", maximum=capacity),
            modes(a["modes"], path + ".modes"), strings(a["executors"], path + ".executors", True),
            strings(a["result_policies"], path + ".result_policies", True),
            location(a["location"], path + ".location"), string(a["public_identity"], path + ".public_identity"),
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
        record(t, path, ("task_id", "version", "required_skills", "input_ref", "input_digest", "budget", "deadline_at", "allowed_modes", "fault_tolerance", "executor", "result_policy"))
        task = TaskSpec(
            string(t["task_id"], path + ".task_id"), integer(t["version"], path + ".version", 1),
            strings(t["required_skills"], path + ".required_skills"), string(t["input_ref"], path + ".input_ref"),
            string(t["input_digest"], path + ".input_digest"), integer(t["budget"], path + ".budget"),
            timestamp(t["deadline_at"], path + ".deadline_at"), modes(t["allowed_modes"], path + ".allowed_modes"),
            integer(t["fault_tolerance"], path + ".fault_tolerance"), string(t["executor"], path + ".executor"),
            string(t["result_policy"], path + ".result_policy"),
        )
        if not re.fullmatch(r"[0-9a-f]{64}", task.input_digest):
            raise InputError(path + ".input_digest", "expected lowercase SHA-256 hex digest")
        if not task.required_skills <= skills:
            raise InputError(path + ".required_skills", "unknown skill identifiers")
        if task.deadline_at <= now:
            raise InputError(path + ".deadline_at", "deadline must be after planning time")
        if task.fault_tolerance and Mode.DIRECT in task.allowed_modes:
            raise InputError(path + ".allowed_modes", "direct mode is incompatible with positive fault tolerance")
        tasks.append(task)
    if not tasks:
        raise InputError("tasks", "batch must not be empty")
    unique(tasks, lambda t: t.task_id, "tasks")
    agent_ids = {a.agent_id for a in agents}
    task_ids = {t.task_id for t in tasks}
    quotes = []
    for i, quote in enumerate(array(data["quotes"], "quotes")):
        path = f"quotes[{i}]"
        record(quote, path, ("task_id", "agent_id", "version", "compute_cost", "communication_costs", "execution_ms", "expires_at"))
        quote = ExecutionQuote(
            string(quote["task_id"], path + ".task_id"), string(quote["agent_id"], path + ".agent_id"),
            integer(quote["version"], path + ".version", 1), integer(quote["compute_cost"], path + ".compute_cost"),
            mode_prices(quote["communication_costs"], path + ".communication_costs"),
            integer(quote["execution_ms"], path + ".execution_ms"), timestamp(quote["expires_at"], path + ".expires_at"),
        )
        if quote.task_id not in task_ids or quote.agent_id not in agent_ids:
            raise InputError(path, "unknown task or agent reference")
        quotes.append(quote)
    unique(quotes, lambda v: (v.task_id, v.agent_id), "quotes")
    ordered_agents = tuple(sorted(agents, key=lambda a: a.agent_id))
    return PlanningSnapshot(
        2, now, skills, ordered_agents,
        tuple(sorted(tasks, key=lambda t: t.task_id)), tuple(sorted(quotes, key=lambda v: (v.task_id, v.agent_id))),
        pairwise_distances(ordered_agents), config,
    )


def load_scenario(path: str | Path) -> PlanningSnapshot:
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
        data = json.loads(Path(path).read_text(), object_pairs_hook=object_pairs, parse_constant=invalid_constant)
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise InputError("$", f"invalid JSON: {exc}") from exc
    return parse_scenario(data)
