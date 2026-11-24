"""Immutable inputs of the networked runtime. Built only by `interfaces/deployment.py`, which
validates every field."""

from dataclasses import dataclass, field
from functools import cached_property

from bft_mas.domain import PlanningSnapshot, stable_id, to_data
from bft_mas.simulation.records import RankBroadcast

CENTRAL_BACKEND = "central-net-v1"        # members report to the orchestrator's collector (as central-sim-v1)
RANK_PBFT_BACKEND = "rank-pbft-net-v1"    # BFT committees run DESIGN.md section 9.7 (as rank-pbft-sim-v1)
PROTOCOLS_BACKEND = "protocols-net-v1"    # BFT committees run 9.7, CFT committees 9.8 (as protocols-sim-v1)
BACKENDS = (CENTRAL_BACKEND, RANK_PBFT_BACKEND, PROTOCOLS_BACKEND)
ORCHESTRATOR = "orchestrator"             # the orchestrator's party name; an agent's is agent:<agent_id>


def agent_party(agent_id: str) -> str:
    return f"agent:{agent_id}"


@dataclass(frozen=True)
class Endpoint:
    party: str               # orchestrator or agent:<agent_id>
    host: str
    port: int
    public_key: str          # Ed25519, 64 hex digits


@dataclass(frozen=True)
class Deployment:
    """Where every party listens and the public key it signs with. Shared by all parties; private keys
    are in separate files, one per party."""
    orchestrator: Endpoint
    agents: tuple[Endpoint, ...]       # sorted by party

    @cached_property
    def parties(self) -> dict[str, Endpoint]:
        return {e.party: e for e in (self.orchestrator,) + self.agents}

    def agent_key(self, agent_id: str) -> str | None:
        endpoint = self.parties.get(agent_party(agent_id))
        return endpoint and endpoint.public_key


@dataclass(frozen=True)
class RankPbftTiming:
    """Time limits of the BFT protocol on a node, in milliseconds (DESIGN.md section 9.7). The ranking
    run takes as long as the model takes, so there is no `ranking_ms`."""
    output_wait_ms: int
    ranking_wait_ms: int
    view_timeout_ms: int
    # rankings to every member (`bft_rank_broadcast`, DEC-153); left out of the identity when absent
    broadcast: RankBroadcast | None = field(default=None, metadata={"omit": None})


@dataclass(frozen=True)
class ProposeAmendRateTiming:
    """Time limits of the CFT protocol on a node, in milliseconds (DESIGN.md section 9.8). A check and a ranking
    take as long as the model takes, so there are no durations."""
    leader_wait_ms: int
    ballot_wait_ms: int
    ranking_wait_ms: int
    store_wait_ms: int


@dataclass(frozen=True)
class Batch:
    """One batch to plan and run over the network."""
    batch_schema_version: int
    planning: PlanningSnapshot
    inputs: tuple[tuple[str, dict], ...]          # artifact reference -> workload payload
    agreement_backend: str
    stop_grace_ms: int
    rank_pbft: RankPbftTiming | None
    propose_amend_rate: ProposeAmendRateTiming | None = None

    def normalized(self) -> dict:
        return {
            "batch_schema_version": self.batch_schema_version,
            "planning_snapshot_id": self.planning.snapshot_id,
            "inputs": {ref: payload for ref, payload in self.inputs},
            "runtime": {"agreement_backend": self.agreement_backend, "stop_grace_ms": self.stop_grace_ms,
                        **({"rank_pbft": to_data(self.rank_pbft)} if self.rank_pbft else {}),
                        **({"propose_amend_rate": to_data(self.propose_amend_rate)} if self.propose_amend_rate else {})},
        }

    @cached_property
    def batch_id(self) -> str:
        return stable_id(self.normalized())
