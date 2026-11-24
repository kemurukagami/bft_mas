"""Immutable simulation input (archive/docs/MILESTONE_2_PLAN.md sections 1 and 4). Built only by
`interfaces/simulation.py`, which validates every field."""

from dataclasses import dataclass, field
from functools import cached_property
from typing import Any

from bft_mas.domain import Mode, PlanningSnapshot, stable_id, to_data

MESSAGE_TYPES = ("request", "result", "completion", "decision", "cancel")
# Messages of the protocol backends: rank, then agree (DESIGN.md section 9.7) between members, and replies to the
# client; then propose, amend, rate (section 9.8, `protocols-sim-v1` only) between members.
PROTOCOL_TYPES = ("output", "ranking", "pre_prepare", "prepare", "commit", "view_change", "new_view", "reply",
                  "ballot", "verdict", "version", "rank_request", "store", "ack", "decided", "takeover")
CLAIMABLE = ("task_id", "task_version", "attempt_id", "epoch", "input_digest", "result_policy",
             "agreement_backend", "sender", "output_digest")


@dataclass(frozen=True)
class ExecutionOverride:
    task_id: str
    agent_id: str
    duration_ms: int


@dataclass(frozen=True)
class LinkOverride:
    region_a: str            # region_a <= region_b
    region_b: str
    latency_ms: int


@dataclass(frozen=True)
class RawResult:
    """A result message as sent: raw output text and claimed metadata, validated only by the collector."""
    output: str
    claimed: tuple[tuple[str, Any], ...] = ()     # overrides of the honest metadata (CLAIMABLE keys)


@dataclass(frozen=True)
class Selector:
    message: str                     # one of MESSAGE_TYPES or PROTOCOL_TYPES
    task_id: str
    agent_id: str | None             # the worker end (the sender of a protocol message); None for decision notices
    occurrence: int | None = None    # only the nth matching send (1-based); None: every one
    to: str | None = None            # protocol messages between members: only those to this member


# Fault script entries. Times are integer milliseconds after batch dispatch.

@dataclass(frozen=True)
class Crash:
    fault_id: str
    agent_id: str
    at_ms: int
    kind: str = "crash"


@dataclass(frozen=True)
class Silent:
    """The member sends nothing for the task: no result and no completion notice."""
    fault_id: str
    task_id: str
    agent_id: str
    kind: str = "silent"


@dataclass(frozen=True)
class ResultOverride:
    """The member sends these result messages, in order, instead of its honest result."""
    fault_id: str
    task_id: str
    agent_id: str
    messages: tuple[RawResult, ...]
    kind: str = "result"


@dataclass(frozen=True)
class Inject:
    """An extra result message from `agent_id` (the authenticated sender, member or not) at `at_ms`."""
    fault_id: str
    task_id: str
    agent_id: str
    at_ms: int
    message: RawResult
    kind: str = "inject"


@dataclass(frozen=True)
class MessageFault:
    fault_id: str
    kind: str                        # delay, drop, or duplicate
    selector: Selector
    extra_ms: int = 0                # delay
    copies: int = 0                  # duplicate
    after_ms: int = 0                # duplicate: copies arrive this long after the original's base delay


@dataclass(frozen=True)
class Partition:
    """Directed links unavailable over [start_ms, end_ms); endpoints are `orchestrator`,
    `agent:<id>`, and `collector:<task_id>`, and every link has exactly one agent end."""
    fault_id: str
    links: tuple[tuple[str, str], ...]
    start_ms: int
    end_ms: int
    kind: str = "partition"


@dataclass(frozen=True)
class Cancel:
    fault_id: str
    task_id: str
    at_ms: int
    kind: str = "cancel"


@dataclass(frozen=True)
class Byzantine:
    """A member of a `rank-pbft-sim-v1` committee that lies in the scripted ways; in everything else
    it follows the protocol. Signatures stay unforgeable: it signs only as itself."""
    fault_id: str
    task_id: str
    agent_id: str
    output_to: tuple[str, ...] | None = None              # send its output only to these members
    outputs: tuple[tuple[tuple[str, ...], str], ...] = ()  # (recipients, raw output): different outputs to different members
    favor: tuple[str, ...] = ()                            # rank these authors' outputs first, the rest in reverse honest order
    omit: tuple[str, ...] = ()                             # as primary, leave out these members' rankings
    equivocate_to: tuple[str, ...] = ()                    # as primary, send these members a second bundle...
    equivocate_omit: tuple[str, ...] = ()                  # ...that leaves out these members' rankings
    silent_primary: bool = False                           # as primary, propose nothing
    forge_prepare: bool = False                            # send prepares under a header the primary never signed
    skip: tuple[str, ...] = ()                             # protocol message types it never sends
    kind: str = "byzantine"


Fault = Crash | Silent | ResultOverride | Inject | MessageFault | Partition | Cancel | Byzantine


@dataclass(frozen=True)
class RankBroadcast:
    """The BFT protocol with rankings broadcast (`protocols/bft_rank_broadcast.py`, DECISIONS DEC-153), in
    milliseconds. Shared by the simulator's and the networked runtime's settings."""
    ranking_deadline_ms: int   # after its run starts, a member's ranking deadline: the same for every member
    ranking_margin_ms: int     # a ranking held less than this before the deadline need not be in the bundle


@dataclass(frozen=True)
class RankPbftSettings:
    """Time limits of the `rank-pbft-sim-v1` backend, in milliseconds (DESIGN.md section 9.7)."""
    ranking_ms: int          # a member's ranking run, its second model run
    output_wait_ms: int      # after its run starts, how long a member waits for all outputs before ranking with n - f
    ranking_wait_ms: int     # after its own ranking, how long the primary waits for all rankings before proposing with 2f + 1
    view_timeout_ms: int     # view v's timer is this times 2^v
    # rankings to every member (`bft_rank_broadcast`); left out of the identity when absent
    broadcast: RankBroadcast | None = field(default=None, metadata={"omit": None})


@dataclass(frozen=True)
class ProposeAmendRateSettings:
    """The CFT protocol of the `protocols-sim-v1` backend, in milliseconds (DESIGN.md section 9.8, DEC-98)."""
    check_ms: int            # a follower's check of the leader's output, with its own version if it rejects
    ranking_ms: int          # a member's ranking of the versions in an amendment round
    leader_wait_ms: int      # how long a follower waits for the first message of a view's leader
    ballot_wait_ms: int      # the ballot's time limit, and a follower's wait after its vote
    ranking_wait_ms: int     # the ranking's time limit, and a follower's wait after its ranking
    store_wait_ms: int       # a follower's wait for the decided notice after its acknowledgement


# Stochastic latency (DECISIONS DEC-38).

@dataclass(frozen=True)
class Distribution:
    kind: str                                   # fixed, exponential, lognormal, or mixture
    value: float | None = None                  # fixed
    mean: float | None = None                   # exponential
    median: float | None = None                 # lognormal
    sigma: float | None = None                  # lognormal
    components: tuple[tuple[float, "Distribution"], ...] = ()    # mixture: (weight, distribution)
    max: float | None = None                    # optional cap on every sample


@dataclass(frozen=True)
class NodeProfile:
    """A model on some hardware: response time = ttft_ms + prefill_ms_per_1k_tokens x prompt/1000
    + output tokens x tpot_ms, times a lognormal jitter with median 1."""
    name: str
    ttft_ms: float
    prefill_ms_per_1k_tokens: float
    tpot_ms: float
    jitter_sigma: float
    output_tokens: tuple[tuple[str, Distribution], ...]     # workload category -> tokens; "default" otherwise


@dataclass(frozen=True)
class LatencyModel:
    seed: int
    replications: int
    profiles: tuple[NodeProfile, ...]
    agents: tuple[tuple[str, str], ...]          # agent -> profile; other agents keep their quotes
    prompt_tokens: tuple[tuple[str, int], ...]   # task -> prompt tokens (default 0)
    link_jitter_sigma: float


@dataclass(frozen=True)
class SimulationInput:
    simulation_schema_version: int
    planning: PlanningSnapshot
    inputs: tuple[tuple[str, dict], ...]                  # artifact reference -> workload payload
    planning_delay_ms: int
    stop_grace_ms: int
    agreement_backend: str
    execution_ms: tuple[ExecutionOverride, ...]
    link_latency_ms: tuple[LinkOverride, ...]
    collector_ms: tuple[tuple[Mode, int], ...]
    faults: tuple[Fault, ...]
    latency_model: LatencyModel | None = None
    rank_pbft: RankPbftSettings | None = None
    propose_amend_rate: ProposeAmendRateSettings | None = None

    def normalized(self) -> dict:
        """Everything but the planning scenario, which is identified by its snapshot ID."""
        return {
            "simulation_schema_version": self.simulation_schema_version,
            "planning_snapshot_id": self.planning.snapshot_id,
            "inputs": {ref: payload for ref, payload in self.inputs},
            "simulation": {
                "planning_delay_ms": self.planning_delay_ms, "stop_grace_ms": self.stop_grace_ms,
                "agreement_backend": self.agreement_backend,
                "execution_ms": to_data(self.execution_ms), "link_latency_ms": to_data(self.link_latency_ms),
                "collector_ms": {str(mode): ms for mode, ms in self.collector_ms},
                "faults": [_fault_data(f) for f in self.faults],
                # Only present when used, so that deterministic inputs keep their identities.
                **({"latency_model": to_data(self.latency_model)} if self.latency_model else {}),
                **({"rank_pbft": to_data(self.rank_pbft)} if self.rank_pbft else {}),
                **({"propose_amend_rate": to_data(self.propose_amend_rate)} if self.propose_amend_rate else {}),
            },
        }

    @cached_property
    def simulation_id(self) -> str:
        return stable_id(self.normalized())


def _fault_data(fault) -> dict:
    """A fault as data; a selector's `to` appears only when set, so that earlier inputs keep their identities."""
    data = to_data(fault)
    if isinstance(fault, MessageFault) and fault.selector.to is None:
        del data["selector"]["to"]
    return data
