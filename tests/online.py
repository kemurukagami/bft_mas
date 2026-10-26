"""Helpers for the networked runtime's tests: deployments on free local ports, clusters of nodes in one
event loop, and the batches of examples/online/ with deadlines and time limits suited to tests."""

import asyncio
from collections import Counter
from copy import deepcopy
from datetime import datetime, timedelta
import json
from pathlib import Path
import socket

from bft_mas.interfaces.deployment import parse_batch, parse_deployment
from bft_mas.network.adapters import ReferenceAdapter
from bft_mas.network.crypto import PrivateKey
from bft_mas.network.node import Node
from bft_mas.network.orchestrator import Orchestrator
from bft_mas.network.records import ORCHESTRATOR, agent_party
from bft_mas.optimization.scip import ScipSolver

ONLINE = Path(__file__).resolve().parents[1] / "examples" / "online"
AGENTS = ("a1", "a2", "a3", "a4")
FAST = {"output_wait_ms": 2000, "ranking_wait_ms": 1000, "view_timeout_ms": 2000}
CFT_FAST = {"leader_wait_ms": 2000, "ballot_wait_ms": 1000, "ranking_wait_ms": 1000, "store_wait_ms": 1000}


def free_ports(n: int) -> list[int]:
    sockets = [socket.socket() for _ in range(n)]
    for s in sockets:
        s.bind(("127.0.0.1", 0))
    ports = [s.getsockname()[1] for s in sockets]
    for s in sockets:
        s.close()
    return ports


def deployment_document(keys: dict, ports: dict | None = None) -> dict:
    parties = sorted(keys, key=lambda p: (p != ORCHESTRATOR, p))
    ports = ports or dict(zip(parties, free_ports(len(parties))))
    return {
        "deployment_schema_version": 1,
        "orchestrator": {"host": "127.0.0.1", "port": ports[ORCHESTRATOR], "public_key": keys[ORCHESTRATOR].public_hex},
        "agents": [{"agent_id": p.partition(":")[2], "host": "127.0.0.1", "port": ports[p], "public_key": keys[p].public_hex}
                   for p in parties if p != ORCHESTRATOR],
    }


def new_keys(agents=AGENTS) -> dict:
    return {ORCHESTRATOR: PrivateKey.generate(), **{agent_party(a): PrivateKey.generate() for a in agents}}


def batch_document(name="bft_f1", deadline_s=None, timing=None, grace_ms=None, backend=None) -> dict:
    data = deepcopy(json.loads((ONLINE / f"{name}.json").read_text()))
    if deadline_s is not None:
        start = datetime.fromisoformat(data["planning"]["planning_time"].replace("Z", "+00:00"))
        for task in data["planning"]["tasks"]:
            task["deadline_at"] = (start + timedelta(seconds=deadline_s)).isoformat()
    runtime = data["runtime"]
    if backend is not None:
        runtime["agreement_backend"] = backend
        if backend == "central-net-v1":
            runtime.pop("rank_pbft", None)
        else:
            runtime.setdefault("rank_pbft", dict(FAST))
        if backend == "protocols-net-v1":
            runtime.setdefault("propose_amend_rate", dict(CFT_FAST))
        else:
            runtime.pop("propose_amend_rate", None)
    if timing is not None:
        runtime["rank_pbft"] = {**FAST, **timing}
    if grace_ms is not None:
        runtime["stop_grace_ms"] = grace_ms
    return data


def batch(name="bft_f1", **changes):
    return parse_batch(batch_document(name, **changes))


async def wait_until(predicate, timeout_s=5.0):
    loop = asyncio.get_running_loop()
    end = loop.time() + timeout_s
    while not predicate():
        if loop.time() > end:
            raise AssertionError("condition not reached in time")
        await asyncio.sleep(0.005)


class Cluster:
    """Nodes for `agents` and the orchestrator's key, on free local ports, in the calling event loop.
    `deployed` lists the agents in the deployment (by default the same)."""

    def __init__(self, agents=AGENTS, adapters=None, behaviors=None, deployed=None):
        deployed = tuple(agents if deployed is None else deployed)
        self.keys = new_keys(sorted(set(agents) | set(deployed)))
        document = deployment_document({p: k for p, k in self.keys.items()
                                        if p == ORCHESTRATOR or p.partition(":")[2] in deployed})
        self.deployment = parse_deployment(document)
        adapters, behaviors = adapters or {}, behaviors or {}
        self.nodes = {a: Node(a, self.keys[agent_party(a)], self.deployment, adapters.get(a, ReferenceAdapter()),
                              behaviors.get(a)) for a in agents if a in deployed}

    async def start(self, skip=()):
        for agent, node in self.nodes.items():
            if agent not in skip:
                await node.start()

    async def stop(self):
        for node in self.nodes.values():
            await node.stop()

    async def orchestrate(self, run_batch):
        return await Orchestrator(run_batch, self.deployment, self.keys[ORCHESTRATOR], ScipSolver()).run()

    def events(self, event: str, agent: str | None = None) -> list[dict]:
        return [e for a, node in sorted(self.nodes.items()) if agent in (None, a)
                for e in node.journal if e["event"] == event]

    def sent(self) -> Counter:
        total = Counter()
        for node in self.nodes.values():
            total.update(node.transport.counts["sent"])
        return total

    def errors(self) -> list[str]:
        return [error for node in self.nodes.values() for error in node.transport.errors]

    def rejected(self) -> Counter:
        total = Counter()
        for node in self.nodes.values():
            total.update(node.transport.rejected)
        return total


def run_cluster(run_batch, **cluster_options):
    """Start a cluster, run one batch on it, stop it; returns (cluster, result)."""
    async def main():
        cluster = Cluster(**cluster_options)
        await cluster.start()
        try:
            return cluster, await cluster.orchestrate(run_batch)
        finally:
            await cluster.stop()
    return asyncio.run(main())


def wide_batch(f: int, **changes):
    """examples/online/bft_f1.json with `3f + 1` agents and fault tolerance `f`: the extra agents copy a4
    a little further east, so the planner must take every agent."""
    data = batch_document("bft_f1", **changes)
    planning = data["planning"]
    base, quote = planning["agents"][3], planning["quotes"][3]
    for i in range(5, 3 * f + 2):
        agent = deepcopy(base)
        agent.update(agent_id=f"a{i}", public_identity=f"agent-key-{i}")
        agent["location"] = {"latitude": 40.0, "longitude": -75.09 - 0.01 * i}
        planning["agents"].append(agent)
        planning["quotes"].append({**quote, "agent_id": f"a{i}"})
    task = planning["tasks"][0]
    task.update(fault_tolerance=f, budget=10_000)
    planning["config"]["agreement_ms"]["bft"][str(f)] = 100 * f
    return parse_batch(data)
