"""Strict decoding of the networked runtime's inputs (DECISIONS DEC-93): the deployment every party
shares, one party's key file, a batch to run, and a node's scripted behavior for tests. Also writes
key files and a deployment on one host for local runs.

Unknown or missing fields, duplicate JSON keys, booleans as integers, and NaN are errors, as in the
scenario and simulation parsers.
"""

import os
from pathlib import Path
import re
import stat

from bft_mas.domain import InputError
from bft_mas.interfaces.scenario import array, integer, parse_scenario, read_json, record, string
from bft_mas.interfaces.simulation import byzantine_behavior, check_inputs, parse_simulation, rank_broadcast
from bft_mas.network.crypto import PrivateKey, is_hex, public_key
from bft_mas.network.records import (
    BACKENDS, CENTRAL_BACKEND, ORCHESTRATOR, PROTOCOLS_BACKEND, RANK_PBFT_BACKEND, Batch, Deployment, Endpoint,
    ProposeAmendRateTiming, RankPbftTiming,
    agent_party,
)

RANK_PBFT_FIELDS = ("output_wait_ms", "ranking_wait_ms", "view_timeout_ms")
PROPOSE_AMEND_RATE_FIELDS = ("leader_wait_ms", "ballot_wait_ms", "ranking_wait_ms", "store_wait_ms")
SAFE_NAME = re.compile(r"[A-Za-z0-9._-]{1,64}")


def _version(data, field):
    if isinstance(data, dict) and field in data and integer(data[field], field) != 1:
        raise InputError(field, "only version 1 is supported")


# -- deployment ------------------------------------------------------------------------------------

def _endpoint(value, path, party, fields=("host", "port", "public_key")) -> Endpoint:
    record(value, path, fields)
    try:
        public_key(value["public_key"])
    except ValueError as exc:
        raise InputError(path + ".public_key", "expected an Ed25519 public key as 64 lowercase hex digits") from exc
    return Endpoint(party, string(value["host"], path + ".host"), integer(value["port"], path + ".port", 1, 65535),
                    value["public_key"])


def parse_deployment(data) -> Deployment:
    _version(data, "deployment_schema_version")
    record(data, "$", ("deployment_schema_version", "orchestrator", "agents"))
    orchestrator = _endpoint(data["orchestrator"], "orchestrator", ORCHESTRATOR)
    agents = []
    for i, raw in enumerate(array(data["agents"], "agents")):
        at = f"agents[{i}]"
        record(raw, at, ("agent_id", "host", "port", "public_key"))
        agent_id = string(raw["agent_id"], at + ".agent_id")
        agents.append(_endpoint({k: raw[k] for k in ("host", "port", "public_key")}, at, agent_party(agent_id)))
    parties = [orchestrator] + agents
    for what, key in (("agent IDs", lambda e: e.party), ("addresses", lambda e: (e.host, e.port)),
                      ("public keys", lambda e: e.public_key)):
        values = [key(e) for e in parties]
        if len(set(values)) != len(values):
            # A key shared by two parties would let one sign as the other.
            raise InputError("agents", f"duplicate {what}")
    return Deployment(orchestrator, tuple(sorted(agents, key=lambda e: e.party)))


def load_deployment(path: str | Path) -> Deployment:
    return parse_deployment(read_json(path))


# -- key files ---------------------------------------------------------------------------------------

def key_document(party: str, key: PrivateKey) -> dict:
    return {"key_schema_version": 1, "party": party, "private_key": key.seed_hex(), "public_key": key.public_hex}


def write_key(path: str | Path, party: str, key: PrivateKey):
    """Create a key file readable only by its owner; never overwrite one."""
    import json

    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as handle:
        handle.write(json.dumps(key_document(party, key), indent=2) + "\n")


def parse_key(data) -> tuple[str, PrivateKey]:
    _version(data, "key_schema_version")
    record(data, "$", ("key_schema_version", "party", "private_key", "public_key"))
    party = string(data["party"], "party")
    if not is_hex(data["private_key"], 64):
        raise InputError("private_key", "expected 64 lowercase hex digits")
    key = PrivateKey.from_seed_hex(data["private_key"])
    if data["public_key"] != key.public_hex:
        raise InputError("public_key", "does not belong to private_key")
    return party, key


def load_key(path: str | Path, party: str, deployment: Deployment) -> PrivateKey:
    """A party's private key; the file must be readable by its owner only and match the deployment."""
    if os.name == "posix" and stat.S_IMODE(os.stat(path).st_mode) & 0o077:
        raise InputError("key", f"{path} is accessible to other users; restrict it with chmod 600")
    found, key = parse_key(read_json(path))
    if found != party:
        raise InputError("key.party", f"the key belongs to {found}, not {party}")
    endpoint = deployment.parties.get(party)
    if endpoint is None:
        raise InputError("key.party", f"{party} is not in the deployment")
    if endpoint.public_key != key.public_hex:
        raise InputError("key.public_key", f"does not match the deployment's public key for {party}")
    return key


# -- batch -------------------------------------------------------------------------------------------

def parse_batch(data) -> Batch:
    _version(data, "batch_schema_version")
    record(data, "$", ("batch_schema_version", "planning", "inputs", "runtime"))
    try:
        snapshot = parse_scenario(data["planning"])
    except InputError as exc:
        raise InputError("planning" if exc.path == "$" else f"planning.{exc.path}", exc.message) from exc
    inputs = check_inputs(data, snapshot, "the networked runtime")
    runtime = record(data["runtime"], "runtime", (), ("agreement_backend", "stop_grace_ms", "rank_pbft",
                                                      "propose_amend_rate"))
    backend = string(runtime.get("agreement_backend", CENTRAL_BACKEND), "runtime.agreement_backend")
    if backend not in BACKENDS:
        raise InputError("runtime.agreement_backend", f"expected one of {', '.join(BACKENDS)}")
    timing = None
    if backend in (RANK_PBFT_BACKEND, PROTOCOLS_BACKEND):
        if "rank_pbft" not in runtime:
            raise InputError("runtime", f"missing fields: rank_pbft (required by {backend})")
        raw = record(runtime["rank_pbft"], "runtime.rank_pbft", RANK_PBFT_FIELDS, ("broadcast",))
        values = {name: integer(raw[name], f"runtime.rank_pbft.{name}") for name in RANK_PBFT_FIELDS}
        if values["view_timeout_ms"] < 1:
            raise InputError("runtime.rank_pbft.view_timeout_ms", "expected integer >= 1")
        timing = RankPbftTiming(**values, broadcast=rank_broadcast(raw, "runtime.rank_pbft"))
    elif "rank_pbft" in runtime:
        raise InputError("runtime.rank_pbft", f"only used with agreement_backend {RANK_PBFT_BACKEND} or {PROTOCOLS_BACKEND}")
    cft_timing = None
    if backend == PROTOCOLS_BACKEND:
        if "propose_amend_rate" not in runtime:
            raise InputError("runtime", f"missing fields: propose_amend_rate (required by {PROTOCOLS_BACKEND})")
        raw = record(runtime["propose_amend_rate"], "runtime.propose_amend_rate", PROPOSE_AMEND_RATE_FIELDS)
        values = {name: integer(raw[name], f"runtime.propose_amend_rate.{name}") for name in PROPOSE_AMEND_RATE_FIELDS}
        for name, value in values.items():
            if value < 1:
                raise InputError(f"runtime.propose_amend_rate.{name}", "expected integer >= 1")
        cft_timing = ProposeAmendRateTiming(**values)
    elif "propose_amend_rate" in runtime:
        raise InputError("runtime.propose_amend_rate", f"only used with agreement_backend {PROTOCOLS_BACKEND}")
    return Batch(1, snapshot, tuple(sorted(inputs.items())), backend,
                 integer(runtime.get("stop_grace_ms", 0), "runtime.stop_grace_ms"), timing, cft_timing)


def load_batch(path: str | Path) -> Batch:
    return parse_batch(read_json(path))


# -- a node's scripted behavior (tests only) ---------------------------------------------------------

def load_behavior(path: str | Path, agent_id: str, deployment: Deployment):
    agents = {party.partition(":")[2] for party in deployment.parties if party != ORCHESTRATOR}
    return byzantine_behavior(read_json(path), "$", agent_id, agents)


# -- a deployment on one host ------------------------------------------------------------------------

def agent_ids(data) -> list[str]:
    """The agents of a batch, a simulation envelope, or a planning scenario."""
    if isinstance(data, dict) and "batch_schema_version" in data:
        snapshot = parse_batch(data).planning
    elif isinstance(data, dict) and "simulation_schema_version" in data:
        snapshot = parse_simulation(data).planning
    else:
        snapshot = parse_scenario(data)
    return sorted(a.agent_id for a in snapshot.agents)


def key_file_name(party: str) -> str:
    name = party.replace(":", "-")
    if not SAFE_NAME.fullmatch(name):
        from hashlib import sha256

        name = "agent-" + sha256(party.encode()).hexdigest()[:16]
    return name + ".key"


def local_deployment(agents: list[str], directory: str | Path, host: str, base_port: int) -> dict:
    """Write a new key per party and a deployment on one host: the orchestrator at `base_port`, the
    agents, in ID order, on the ports after it. Refuses to overwrite an existing deployment."""
    import json

    integer(base_port, "base_port", 1, 65535 - len(agents))
    directory = Path(directory)
    target = directory / "deployment.json"
    if target.exists():
        raise InputError("dir", f"{target} already exists")
    (directory / "keys").mkdir(parents=True, exist_ok=True)
    parties = [ORCHESTRATOR] + [agent_party(a) for a in agents]
    keys, files = {}, {}
    for party in parties:
        keys[party] = PrivateKey.generate()
        files[party] = directory / "keys" / key_file_name(party)
        if files[party].exists():
            raise InputError("dir", f"{files[party]} already exists")
    for party in parties:
        write_key(files[party], party, keys[party])
    document = {
        "deployment_schema_version": 1,
        "orchestrator": {"host": host, "port": base_port, "public_key": keys[ORCHESTRATOR].public_hex},
        "agents": [{"agent_id": a, "host": host, "port": base_port + 1 + i, "public_key": keys[agent_party(a)].public_hex}
                   for i, a in enumerate(agents)],
    }
    parse_deployment(document)
    target.write_text(json.dumps(document, indent=2) + "\n")
    return {"deployment": str(target), "keys": {party: str(files[party]) for party in parties}}
